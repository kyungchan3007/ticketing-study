"""7장 인프라 테스트 도우미 (T-44). docs/tasks/api-harness.md 7절의 접점만 쓴다.

- `docker compose up -d --build --wait` 로 postgres, app1, app2, app3, nginx 를 띄우고 127.0.0.1:8080 으로 보낸다.
- 세 앱의 DB 는 tkt_infra. 테스트마다 backend.db.migrate / backend.seed.reset 으로 다시 준비한다(테스트 전용 HTTP 경로 없음).
- docker 가 없거나 서비스가 안 뜨면 건너뛰지 않고 실패한다. 실패 이유는 메시지에 적는다.
- 속도 제한(사용자별)이 테스트 사이에 남지 않도록 사용자 이름은 호출마다 새로 만든다.
- 준비가 테스트 본문 안에서 실패해야 FAIL 로 보이므로, fixture 는 아무것도 하지 않고 테스트가 첫 줄에서 infra.ready() 를 부른다.
- 끝나도 compose 는 내리지 않는다(다음 실행이 빠르고, postgres 도 원래 계속 떠 있다). app2 는 건드린 테스트가 직접 다시 띄운다.
"""

from __future__ import annotations

import os
import subprocess
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

import httpx
import jsonschema
import psycopg
import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
SPEC = yaml.safe_load((ROOT / "docs" / "openapi.yaml").read_text(encoding="utf-8"))
BASE = "http://127.0.0.1:8080"
INFRA_URL = os.environ.get("TEST_INFRA_DATABASE_URL", "postgresql+psycopg://tkt:tkt@localhost:5432/tkt_infra")
SERVICES = ["postgres", "app1", "app2", "app3", "nginx"]
APPS = {"app1", "app2", "app3"}
PERFORMANCES = [
    {"id": "P1", "title": "공연 A", "seats": ["A1", "A2", "A3"]},
    {"id": "P2", "title": "공연 B", "seats": ["B1"]},
]
AUTO = object()  # seatmap(user=AUTO): 호출마다 새 사용자 이름
_STACK: dict = {}  # 한 번 시도한 결과(성공 None, 실패 메시지). 테스트마다 몇 분짜리 빌드를 되풀이하지 않는다.


def operation(operation_id: str):
    for path, item in SPEC["paths"].items():
        for method, op in item.items():
            if isinstance(op, dict) and op.get("operationId") == operation_id:
                return path, method.upper(), op
    raise AssertionError(f"계약에 operationId '{operation_id}' 가 없다")


def ok_status(operation_id: str) -> int:
    codes = sorted(int(c) for c in operation(operation_id)[2]["responses"] if str(c).startswith("2"))
    assert len(codes) == 1, f"{operation_id} 의 성공 코드가 하나가 아니다: {codes}"
    return codes[0]


def validate(body, schema_name: str) -> None:
    schema = {"$ref": f"#/components/schemas/{schema_name}", "components": SPEC["components"]}
    jsonschema.validate(body, schema)


def compose(*args: str, timeout: int = 900) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(
            ["docker", "compose", *args], cwd=ROOT, capture_output=True, text=True, timeout=timeout
        )
    except FileNotFoundError:
        pytest.fail("docker 명령을 찾을 수 없다. docker 를 설치하고 켜야 인프라 테스트를 돌릴 수 있다")
    except subprocess.TimeoutExpired:
        pytest.fail(f"`docker compose {' '.join(args)}` 가 {timeout}초 안에 끝나지 않았다")


def _bring_up() -> None:
    """compose 로 다섯 서비스를 띄우고 8080 이 받을 때까지 기다린다. 실패하면 이유를 담아 pytest.fail."""
    up = compose("up", "-d", "--build", "--wait")
    if up.returncode != 0:
        pytest.fail(f"`docker compose up -d --build --wait` 실패(코드 {up.returncode}): {(up.stderr or up.stdout).strip()[-800:]}")
    running = set(compose("ps", "--services", "--status", "running").stdout.split())
    missing = [s for s in SERVICES if s not in running]
    if missing:
        pytest.fail(f"compose 에 서비스 {missing} 가 없거나 떠 있지 않다(떠 있는 것: {sorted(running)})")
    deadline = time.monotonic() + 60
    last = None
    while time.monotonic() < deadline:
        try:
            last = httpx.get(BASE + operation("listPerformances")[0], timeout=3).status_code
            if last == 200:
                return
        except httpx.HTTPError as exc:
            last = f"{type(exc).__name__}: {exc}"
        time.sleep(0.5)
    pytest.fail(f"60초 안에 {BASE} 가 200 으로 답하지 않았다(마지막: {last})")


class Infra:
    base = BASE
    url = INFRA_URL

    def ready(self) -> "Infra":
        """서비스가 떠 있는지 확인하고(처음 한 번은 띄운다) tkt_infra 를 다시 준비한다. 안 되면 FAIL."""
        if "result" not in _STACK:
            try:
                _bring_up()
                _STACK["result"] = None
            except pytest.fail.Exception as exc:
                _STACK["result"] = str(exc)
        if _STACK["result"] is not None:
            pytest.fail(_STACK["result"], pytrace=False)
        import backend.db
        import backend.seed

        backend.db.migrate(self.url)
        backend.seed.reset(self.url, PERFORMANCES)
        return self

    def user(self) -> str:
        """이 호출에서 처음 쓰는 사용자 이름(속도 제한이 테스트 사이에 남지 않게)."""
        return f"u-{uuid.uuid4().hex[:12]}"

    def key(self) -> str:
        return f"key-{uuid.uuid4().hex}"

    def client(self) -> httpx.Client:
        return httpx.Client(base_url=BASE, timeout=30)

    def sql(self, query, args=()):
        with psycopg.connect(self.url.replace("postgresql+psycopg", "postgresql"), autocommit=True) as conn:
            cur = conn.execute(query, args)
            return cur.fetchall() if cur.description else None

    def seatmap(self, client, user=AUTO, perf="P1") -> httpx.Response:
        """좌석맵 조회. user 를 안 주면 호출마다 새 사용자 이름을 붙인다(헤더 없는 요청은 접속 주소별로 세어져
        모두 한 통에 들어가 429 에 걸리므로). 헤더 없는 요청 자체를 보려면 user=None 을 준다(AC-06-8)."""
        path = operation("getSeatMap")[0].format(performance_id=perf)
        user = self.user() if user is AUTO else user
        return client.get(path, headers={"X-User-Id": user} if user else {})

    def hold(self, client, user, seat="A1", perf="P1") -> httpx.Response:
        path = operation("holdSeat")[0].format(performance_id=perf, seat_id=seat)
        return client.post(path, headers={"X-User-Id": user})

    def confirm(self, client, user, hold_id, key) -> httpx.Response:
        path = operation("confirmBooking")[0].format(hold_id=hold_id)
        return client.post(path, headers={"X-User-Id": user, "Idempotency-Key": key})

    @contextmanager
    def app2_stopped(self):
        """app2 를 멈춘 채로 본문을 실행하고, 끝나면(실패해도) 다시 띄워 8080 이 app2 를 다시 받을 때까지 기다린다."""
        stop = compose("stop", "app2")
        try:
            assert stop.returncode == 0, f"`docker compose stop app2` 실패: {(stop.stderr or stop.stdout).strip()[-400:]}"
            yield
        finally:
            start = compose("start", "app2")
            seen: set = set()
            deadline = time.monotonic() + 60
            with httpx.Client(base_url=BASE, timeout=5) as c:
                while time.monotonic() < deadline and "app2" not in seen:
                    for _ in range(6):
                        try:
                            seen.add(self.seatmap(c).headers.get("X-App-Id"))
                        except httpx.HTTPError:
                            pass
                    time.sleep(0.5)
            assert start.returncode == 0 and "app2" in seen, (
                f"app2 를 다시 띄우지 못했다(start 코드 {start.returncode}, 60초 동안 본 X-App-Id {sorted(map(str, seen))})"
            )

    # ---- T-47: 앱 전체 멈춤, app2 일시 정지
    def _wait_all_apps(self, what: str, timeout: float = 90) -> None:
        """8080 으로 조회를 보내 app1·app2·app3 이 모두 답할 때까지 기다린다. 못 기다리면 AssertionError."""
        seen: set = set()
        deadline = time.monotonic() + timeout
        with httpx.Client(base_url=BASE, timeout=5) as c:
            while time.monotonic() < deadline and seen != APPS:
                for _ in range(6):
                    try:
                        seen.add(self.seatmap(c).headers.get("X-App-Id"))
                    except httpx.HTTPError:
                        pass
                seen &= APPS
                time.sleep(0.5)
        assert seen == APPS, f"{what} 뒤 {timeout:.0f}초 안에 세 앱이 모두 답하지 않았다(본 X-App-Id {sorted(seen)})"

    @contextmanager
    def all_apps_stopped(self):
        """app1·app2·app3 을 모두 멈춘 채로 본문을 실행하고, 끝나면(실패해도) 다시 띄워 세 앱이 답할 때까지 기다린다."""
        stop = compose("stop", "app1", "app2", "app3")
        try:
            assert stop.returncode == 0, f"`docker compose stop app1 app2 app3` 실패: {(stop.stderr or stop.stdout).strip()[-400:]}"
            yield
        finally:
            start = compose("start", "app1", "app2", "app3")
            assert start.returncode == 0, f"`docker compose start app1 app2 app3` 실패: {(start.stderr or start.stdout).strip()[-400:]}"
            self._wait_all_apps("세 앱을 다시 띄운")

    @contextmanager
    def app2_paused(self):
        """app2 를 일시 정지(연결은 받지만 응답하지 않음)한 채로 본문을 실행하고, 끝나면(실패해도) unpause 하고 세 앱이 답할 때까지 기다린다."""
        pause = compose("pause", "app2")
        try:
            assert pause.returncode == 0, f"`docker compose pause app2` 실패: {(pause.stderr or pause.stdout).strip()[-400:]}"
            yield
        finally:
            unpause = compose("unpause", "app2")
            assert unpause.returncode == 0, f"`docker compose unpause app2` 실패: {(unpause.stderr or unpause.stdout).strip()[-400:]}"
            self._wait_all_apps("app2 를 되살린")
