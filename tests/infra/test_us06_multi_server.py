"""US-06 서버 세 대와 Nginx (docs/stories/US-06-multi-server.md)

실제 컨테이너(app1·app2·app3·nginx)에 8080 으로 보낸다. 시각은 주입하지 않는다.
테스트마다 첫 줄에서 infra.ready() 로 서비스를 확인하고 tkt_infra 를 다시 준비한다(안 되면 FAIL).
"""

from __future__ import annotations

import collections
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest

from infra_support import APPS, BASE, compose, ok_status, validate


def _count_apps(responses) -> collections.Counter:
    return collections.Counter(r.headers.get("X-App-Id") for r in responses)


def _fire_together(n, make_request):
    """n 개 요청을 barrier 앞에서 기다렸다가 한꺼번에 보낸다. (응답 또는 예외) 목록."""
    barrier = threading.Barrier(n)

    def one(i):
        with httpx.Client(base_url="http://127.0.0.1:8080", timeout=30) as client:
            barrier.wait(timeout=15)
            try:
                return make_request(client, i)
            except httpx.HTTPError as exc:
                return exc

    with ThreadPoolExecutor(n) as pool:
        return list(pool.map(one, range(n)))


def _dist(results) -> str:
    c = collections.Counter(r.status_code if isinstance(r, httpx.Response) else type(r).__name__ for r in results)
    return ", ".join(f"{k}: {v}건" for k, v in sorted(c.items(), key=str))


def test_us06_ac06_1_requests_spread_over_three_apps(infra):
    """US-06 / AC-06-1: 좌석맵 조회 30건을 차례로 보내면(요청마다 다른 사용자로) 30건 모두 2xx 이고 X-App-Id 로 세면 app1·app2·app3 이 모두 받았고 앱마다 8~12건이다"""
    infra.ready()
    with infra.client() as client:
        responses = [infra.seatmap(client) for _ in range(30)]
    bad = [r.status_code for r in responses if not 200 <= r.status_code < 300]
    assert not bad, f"2xx 가 아닌 응답이 있다: {bad}"
    counts = _count_apps(responses)
    assert set(counts) == APPS, f"세 앱이 모두 받아야 한다: {dict(counts)}"
    assert all(8 <= n <= 12 for n in counts.values()), f"앱마다 8~12건이어야 한다: {dict(counts)}"


def test_us06_ac06_2_one_user_flood_gets_429(infra):
    """US-06 / AC-06-2: 같은 X-User-Id 로 좌석맵 조회 30건을 한꺼번에 보내면 429 가 1건 이상, 2xx 는 12건 이하, 모든 429 는 Retry-After(1 이상 정수)와 {code: RATE_LIMITED, message}, 직후 다른 사용자는 2xx"""
    infra.ready()
    flooder = infra.user()
    results = _fire_together(30, lambda client, i: infra.seatmap(client, user=flooder))
    errors = [r for r in results if not isinstance(r, httpx.Response)]
    assert not errors, f"응답을 못 받은 요청이 있다: {_dist(results)}"
    ok = [r for r in results if 200 <= r.status_code < 300]
    limited = [r for r in results if r.status_code == 429]
    assert len(ok) + len(limited) == 30, f"2xx 와 429 외의 응답이 있다: {_dist(results)}"
    assert len(limited) >= 1, f"429 가 하나도 없다: {_dist(results)}"
    assert len(ok) <= 12, f"2xx 가 12건을 넘었다(초당 5건, burst 10): {_dist(results)}"
    for r in limited:
        retry = r.headers.get("Retry-After")
        assert retry is not None and retry.isdigit() and int(retry) >= 1, f"Retry-After 가 1 이상의 정수가 아니다: {retry!r}"
        body = r.json()
        validate(body, "Error")
        assert body["code"] == "RATE_LIMITED", body
    with infra.client() as client:
        other = infra.seatmap(client, user=infra.user())
    assert 200 <= other.status_code < 300, f"다른 사용자의 요청이 막혔다: {other.status_code} {other.text}"


def test_us06_ac06_3_reads_continue_when_one_app_stops(infra):
    """US-06 / AC-06-3: app2 를 멈추면 10초 안에 좌석맵 조회가 모두 2xx 이고 X-App-Id 가 app1·app3 뿐인 상태가 되고, 이후 20건 연속 요청에서도 5xx 가 없다"""
    infra.ready()
    with infra.app2_stopped():
        stopped_at = time.monotonic()
        seen: list = []
        reached = False
        with infra.client() as client:
            while time.monotonic() - stopped_at < 10:
                batch = []
                for _ in range(6):
                    try:
                        batch.append(infra.seatmap(client))
                    except httpx.HTTPError as exc:
                        batch.append(exc)
                seen.append(_dist(batch))
                if all(isinstance(r, httpx.Response) and 200 <= r.status_code < 300 for r in batch) and {
                    r.headers.get("X-App-Id") for r in batch
                } <= {"app1", "app3"}:
                    reached = True
                    break
                time.sleep(0.3)
            assert reached, f"멈춘 뒤 10초 안에 '모두 2xx, app1·app3 뿐' 이 되지 않았다. 묶음별 분포: {seen}"
            later = [infra.seatmap(client) for _ in range(20)]
        assert not [r.status_code for r in later if r.status_code >= 500], f"이후 연속 요청에 5xx 가 있다: {_dist(later)}"
        assert {r.headers.get("X-App-Id") for r in later} <= {"app1", "app3"}, f"멈춘 app2 가 답했다: {dict(_count_apps(later))}"


@pytest.mark.parametrize("app2_stopped", [False, True], ids=["all_apps_up", "app2_stopped"])
def test_us06_ac06_4_same_key_retries_make_one_booking(infra, app2_stopped):
    """US-06 / AC-06-4: u1 이 8080 으로 홀드한 뒤 같은 Idempotency-Key 로 예매 요청을 차례로 3번, 동시에 10번 보내면(app2 를 멈춘 경우 포함) 2xx 의 booking_id 는 모두 같고 DB 의 그 홀드 예매 줄은 1개, 5xx 를 받은 요청은 같은 키로 다시 보내면 같은 booking_id"""
    infra.ready()
    user, key = infra.user(), infra.key()
    with infra.client() as client:
        held = infra.hold(client, user)
        assert held.status_code == ok_status("holdSeat"), f"홀드 실패: {held.status_code} {held.text}"
        hold_id = held.json()["hold_id"]

    def run():
        sequential = []
        with infra.client() as client:
            for _ in range(3):
                try:
                    sequential.append(infra.confirm(client, user, hold_id, key))
                except httpx.HTTPError as exc:
                    sequential.append(exc)
        concurrent = _fire_together(10, lambda client, i: infra.confirm(client, user, hold_id, key))
        return sequential + concurrent

    if app2_stopped:
        with infra.app2_stopped():
            results = run()
    else:
        results = run()

    responses = [r for r in results if isinstance(r, httpx.Response)]
    ok = [r for r in responses if r.status_code == ok_status("confirmBooking")]
    assert ok, f"2xx 응답이 하나도 없다: {_dist(results)}"
    ids = set()
    for r in ok:
        validate(r.json(), "Booking")
        ids.add(r.json()["booking_id"])
    assert len(ids) == 1, f"2xx 의 booking_id 가 하나가 아니다: {sorted(ids)} ({_dist(results)})"
    rows = infra.sql("select booking_id from bookings where hold_id = %s", (hold_id,))
    assert len(rows) == 1 and rows[0][0] in ids, f"그 홀드의 예매 줄이 1개가 아니다: {rows} / 응답 booking_id {sorted(ids)}"
    failed = [r for r in results if not isinstance(r, httpx.Response) or r.status_code >= 500]
    if failed:  # 5xx(Nginx 502 포함)나 연결 오류를 받았다면, 같은 키로 다시 보내면 같은 예매가 나와야 한다
        with infra.client() as client:
            for _ in range(5):
                again = infra.confirm(client, user, hold_id, key)
                if again.status_code != 429:  # 속도 제한이면 잠깐 기다렸다가 다시
                    break
                time.sleep(1.2)
        assert again.status_code == ok_status("confirmBooking"), f"같은 키 재시도가 2xx 가 아니다: {again.status_code} {again.text}"
        assert again.json()["booking_id"] == next(iter(ids)), "같은 키 재시도의 booking_id 가 다르다"


def test_us06_ac06_5_gateway_error_is_common_error_shape(infra):
    """US-06 / AC-06-5: app1·app2·app3 을 모두 멈추고 좌석맵을 조회하면 502·503·504 중 하나이고 Content-Type 이 application/json, 본문은 {code: INTERNAL_ERROR, message}(HTML 아님), 끝나면 세 앱을 다시 띄운다"""
    infra.ready()
    with infra.all_apps_stopped():
        with infra.client() as client:
            resp = infra.seatmap(client)
        assert resp.status_code in (502, 503, 504), f"Nginx 가 502·503·504 로 답해야 한다: {resp.status_code} {resp.text[:120]!r}"
        content_type = resp.headers.get("Content-Type", "")
        assert content_type.startswith("application/json"), f"Content-Type 이 application/json 이 아니다: {content_type!r} / 본문 {resp.text[:80]!r}"
        body = resp.json()
        validate(body, "Error")
        assert body["code"] == "INTERNAL_ERROR", body


def test_us06_ac06_6_unresponsive_app_does_not_stall_reads(infra):
    """US-06 / AC-06-6: app2 를 pause(연결은 받지만 응답 없음)한 채 좌석맵 조회 6건을 차례로 보내면 6건 모두 2xx, 각 요청은 10초 안에 끝나고 X-App-Id 는 app1·app3 뿐, 끝나면 app2 를 unpause 한다"""
    infra.ready()
    with infra.app2_paused():
        rows = []  # (걸린 시간, 상태 또는 예외 이름, X-App-Id)
        with httpx.Client(base_url="http://127.0.0.1:8080", timeout=90) as client:
            for _ in range(6):
                start = time.monotonic()
                try:
                    resp = infra.seatmap(client)
                    rows.append((time.monotonic() - start, resp.status_code, resp.headers.get("X-App-Id")))
                except httpx.HTTPError as exc:
                    rows.append((time.monotonic() - start, type(exc).__name__, None))
    shown = [f"{t:.2f}s {s} {a}" for t, s, a in rows]
    assert all(isinstance(s, int) and 200 <= s < 300 for _, s, _ in rows), f"6건이 모두 2xx 가 아니다: {shown}"
    assert all(t < 10 for t, _, _ in rows), f"10초 안에 끝나지 않은 요청이 있다: {shown}"
    assert {a for _, _, a in rows} <= {"app1", "app3"}, f"멈춘 app2 의 응답이 섞였다: {shown}"


NGINX_UP_WAIT = 15  # app2 를 멈춘 채 nginx 를 재시작한 뒤 8080 이 2xx 로 답하기를 기다리는 최대 시간(초)
APP2_BACK_WAIT = 30  # app2 를 다시 켠 뒤(nginx 재시작 없이) X-App-Id: app2 가 보이기를 기다리는 최대 시간(초)


def _nginx_diagnosis() -> str:
    """nginx 컨테이너 상태와 로그 끝 줄(실패 메시지용)."""
    state = compose("ps", "--all", "--format", "{{.Service}} {{.State}}").stdout.strip().replace("\n", " / ")
    logs = compose("logs", "--no-log-prefix", "--tail", "3", "nginx")
    tail = (logs.stdout + logs.stderr).strip().splitlines()
    return f"compose 상태: {state} / nginx 로그 끝: {tail[-1] if tail else '(없음)'}"


def test_us06_ac06_7_nginx_restart_with_app_down(infra):
    """US-06 / AC-06-7: app2 를 멈춘 채 nginx 를 재시작해도 nginx 가 떠서(15초 안에) 좌석맵 조회가 2xx 이고 X-App-Id 는 app1·app3 뿐이며, app2 를 다시 켜면(nginx 재시작 없이) 30초 안에 app2 가 다시 받고 그동안 5xx 가 없다"""
    infra.ready()
    try:
        stop = compose("stop", "app2")
        assert stop.returncode == 0, f"`docker compose stop app2` 실패: {(stop.stderr or stop.stdout).strip()[-300:]}"
        compose("restart", "nginx")  # 실패해도 여기서는 판정하지 않는다. 8080 이 받는지로 판정한다
        last = None
        up = False
        deadline = time.monotonic() + NGINX_UP_WAIT
        with httpx.Client(base_url=BASE, timeout=5) as client:
            while time.monotonic() < deadline:
                try:
                    resp = infra.seatmap(client)
                    last = resp.status_code
                    if 200 <= resp.status_code < 300:
                        up = True
                        break
                except httpx.HTTPError as exc:
                    last = f"{type(exc).__name__}: {exc}"
                time.sleep(0.5)
            assert up, f"nginx 재시작 뒤 {NGINX_UP_WAIT}초 안에 8080 이 2xx 로 답하지 않았다(마지막 {last}). {_nginx_diagnosis()}"
            during = [infra.seatmap(client) for _ in range(12)]
            assert all(200 <= r.status_code < 300 for r in during), f"app2 가 꺼진 동안 2xx 가 아닌 응답이 있다: {_dist(during)}"
            assert {r.headers.get("X-App-Id") for r in during} <= {"app1", "app3"}, f"멈춘 app2 가 답했다: {dict(_count_apps(during))}"

            start = compose("start", "app2")  # nginx 는 다시 시작하지 않는다
            assert start.returncode == 0, f"`docker compose start app2` 실패: {(start.stderr or start.stdout).strip()[-300:]}"
            seen, bad = set(), []
            deadline = time.monotonic() + APP2_BACK_WAIT
            while time.monotonic() < deadline and "app2" not in seen:
                try:
                    resp = infra.seatmap(client)
                    seen.add(resp.headers.get("X-App-Id"))
                    if resp.status_code >= 500:
                        bad.append(resp.status_code)
                except httpx.HTTPError as exc:
                    bad.append(type(exc).__name__)
                time.sleep(0.2)
            assert not bad, f"app2 를 다시 켜는 동안 5xx 나 연결 오류가 있었다: {collections.Counter(bad)}"
            assert "app2" in seen, f"app2 를 켠 뒤 {APP2_BACK_WAIT}초 안에 X-App-Id: app2 가 나오지 않았다(본 값 {sorted(map(str, seen))}). {_nginx_diagnosis()}"
    finally:  # 실패하든 성공하든 app2 와 nginx 를 다시 띄우고 세 앱이 보일 때까지 기다린다
        compose("start", "app2")
        compose("start", "nginx")
        infra._wait_all_apps("app2·nginx 를 다시 띄운")


def test_us06_ac06_8_headerless_requests_limited_per_address(infra):
    """US-06 / AC-06-8: X-User-Id 없이 좌석맵 조회 30건을 한꺼번에 보내면(모두 같은 접속 주소) 429 가 1건 이상, 2xx 는 12건 이하, 모든 429 는 Retry-After(1 이상 정수)와 {code: RATE_LIMITED, message}, 직후 X-User-Id 가 있는 요청은 2xx"""
    infra.ready()
    try:
        results = _fire_together(30, lambda client, i: infra.seatmap(client, user=None))
        errors = [r for r in results if not isinstance(r, httpx.Response)]
        assert not errors, f"응답을 못 받은 요청이 있다: {_dist(results)}"
        ok = [r for r in results if 200 <= r.status_code < 300]
        limited = [r for r in results if r.status_code == 429]
        assert len(ok) + len(limited) == 30, f"2xx 와 429 외의 응답이 있다: {_dist(results)}"
        assert len(limited) >= 1, f"429 가 하나도 없다(헤더 없는 요청을 세지 않는 것으로 보인다): {_dist(results)}"
        assert len(ok) <= 12, f"2xx 가 12건을 넘었다(초당 5건, burst 10): {_dist(results)}"
        for r in limited:
            retry = r.headers.get("Retry-After")
            assert retry is not None and retry.isdigit() and int(retry) >= 1, f"Retry-After 가 1 이상의 정수가 아니다: {retry!r}"
            body = r.json()
            validate(body, "Error")
            assert body["code"] == "RATE_LIMITED", body
        with infra.client() as client:
            with_header = infra.seatmap(client)  # X-User-Id 가 있는 요청(새 사용자)
        assert 200 <= with_header.status_code < 300, f"사용자 아이디가 있는 요청이 접속 주소 한도에 막혔다: {with_header.status_code} {with_header.text}"
    finally:
        time.sleep(3)  # 접속 주소 통이 다시 차도록(초당 5건, burst 10 → 2초) 기다려 다른 테스트에 남기지 않는다

