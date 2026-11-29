<div align="center">

# 🎫 ticketing-study

**현업에서 쓰던 에이전트 팀 방식을 다시 만들어 보며, 콘서트 좌석 예매 서비스를 처음부터 구현하는 학습 기록**

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![pytest](https://img.shields.io/badge/tests-133-0A9EDC?logo=pytest&logoColor=white)
![OpenRig](https://img.shields.io/badge/OpenRig-agent%20team-555555)

</div>

| 형태 | 역할 |
| --- | --- |
| 개인 학습 프로젝트 | 요구 정의, 결과 검수 (구현은 AI 에이전트 팀) |

---

## 1. 한눈에 보기

- **목표**: 현업에서 쓰던 에이전트 팀 방식을 다시 만들어 보고, 생산성이 떨어진 원인을 찾아 고칩니다.
- **기준**: 좌석 하나는 한 번만 팔려야 합니다.
- **지금까지 결과**: 500명이 같은 좌석을 동시에 잡으면 성공 1, 거절 499, 서버 오류 0이었습니다.

| 섹션 | 주제 | 상태 | 한 일 | 기록 |
| --- | --- | --- | --- | --- |
| 1 | 팀과 문서 | ✅ 완료 | 역할 4개, 테스트 수정 차단 훅, API 계약 | [#1](../../issues/1) |
| 2 | 첫 서버와 트래픽 계산 | ✅ 완료 | FastAPI 서버, 트래픽 계산, review 권한 축소 | [#13](../../issues/13) |
| 3 | 동시성과 결제 | 🔄 진행 중 | 동시 홀드, 두 단계 결제, 멱등성 | [#25](../../issues/25) |
| 4 | Nginx, Redis, 대기열 | ⏳ 예정 | | |
| 5 | Kafka와 쿠버네티스 | ⏳ 예정 | | |
| 6 | 화면과 모의 면접 | ⏳ 예정 | | |

<sub>인프런 강의 「실리콘밸리 개발자와 함께 보는 티켓 예매 시스템 디자인」의 설계 순서를 따르고, 현업 방식을 더했습니다.</sub>

## 2. 핵심 숫자

| 항목 | 결과 | 근거 |
| --- | --- | --- |
| 같은 좌석 동시 홀드 500명 | 201 1건, 409 499건, 5xx 0건 | [concurrency.md](docs/concurrency.md) |
| 같은 홀드 동시 확정 20번 | 200 1건, 409 19건, 5xx 0건 | [concurrency.md](docs/concurrency.md) |
| 홀드 처리량 (로컬) | 초당 약 1,000~1,200건 | `bench_hold.py` |
| 잠금 없이 돌렸을 때 | 201 4건 (이중 홀드) | [concurrency.md](docs/concurrency.md) |
| 전체 테스트 | 133개 통과 | `uv run pytest` |

<details>
<summary><b>홀드 처리량 상세 (현재 방식 FOR UPDATE)</b></summary>

`uv run python scripts/bench_hold.py --runs 10`, 10라운드 중앙값(괄호는 범위)입니다.

| 경우 | 요청 | 처리량(건/초) | p50(ms) | p95(ms) | 201 / 409 / 5xx |
| --- | ---: | ---: | ---: | ---: | --- |
| 같은 좌석 500명 | 500 | 1,020 (939~1,040) | 309 (294~353) | 409 (396~454) | 1 / 499 / 0 |
| 다른 좌석 100석, 100명 | 100 | 1,038 (850~1,135) | 80 (66~87) | 90 (77~105) | 100 / 0 / 0 |
| 100석에 500명 (좌석당 5명) | 500 | 1,174 (1,046~1,250) | 338 (307~421) | 373 (351~452) | 100 / 400 / 0 |

- 서버 한 대(워커 4개), 클라이언트, PostgreSQL이 모두 같은 노트북에 있는 로컬 측정입니다.
- 트래픽 계산의 최대 약 21.5만 건/초(대부분 순번 확인 폴링)는 이 처리량의 약 200배입니다. 폴링은 예매 서버가 아니라 대기열에서 받아야 한다고 봤습니다.

</details>

## 3. 문제 해결

| 문제 | 원인 | 해결 |
| --- | --- | --- |
| 동시 홀드 500건에서 500 오류 148~261건 | 연결 120개가 DB 한도 100 초과 | 워커당 연결 풀 30 → 15 |
| 만료 판단이 잠금 대기 전 시각 | 시각을 잠금 전에 받음 | 잠금 뒤에 시각을 읽도록 변경 |
| 3000자 Idempotency-Key로 500 오류 | 인덱스 크기 한도 초과 | 키와 사용자 ID를 1~255자로 제한 |
| 500명 동시 테스트가 간헐 실패 | macOS 연결 대기열 한도 128 | 알려진 불안정으로 기록 |
| review가 가장 넓은 권한으로 실행 | 모든 자리가 같은 권한 정책 | review를 읽기 전용으로 변경 |
| server가 고친 내용을 test가 모름 | lead가 전달을 빠뜨림 | 바꾼 자리가 직접 알리는 규칙 추가 |

<details>
<summary><b>문제별 상세</b></summary>

**동시 홀드 500건에서 서버 오류**
- 성공은 매번 1건이었지만 `500 INTERNAL_ERROR`가 148~261건 나왔습니다.
- 워커 4개 × 연결 풀 30 = 120 연결이 PostgreSQL `max_connections` 100을 넘었습니다(`too many clients already`).
- 워커당 연결 풀을 15(`pool_size` 10 + `max_overflow` 5)로 줄였습니다. 서버를 늘릴 때는 `인스턴스 수 × 워커 수 × 15`가 한도 이하인지 다시 확인합니다.

**만료 판단이 잠금 대기 전 시각**
- 현재 시각을 FastAPI 의존성(`Depends(get_now)`)으로 받아, 잠금을 얻기 전에 시각이 정해졌습니다.
- 잠금을 얻은 뒤 `clock.get_now()`를 부르도록 바꿨습니다. 잠금 대기는 `pg_stat_activity`에서 실제 대기를 확인한 뒤 시각을 바꿔 재현했습니다.

**긴 Idempotency-Key로 서버 오류**
- review가 처음에 놓쳤고, 셸에서 무작위 3000자 키로 직접 재현해 찾았습니다.
- `(user_id, idempotency_key)` 인덱스의 btree 한도(약 2704바이트)를 넘었습니다. 같은 글자를 반복한 키는 압축돼 재현되지 않았습니다.
- 두 값을 각각 1~255자로 제한해, 합쳐도 최악의 UTF-8 기준 약 2040바이트가 되게 했습니다.

**500명 동시 테스트 간헐 실패**
- 특정 실행 순서에서 6번 중 3번 실패했습니다. 연결 오류만 났고 5xx와 중복 성공은 0건이었습니다.
- `kern.ipc.somaxconn`을 128에서 1024로 올리자 6번 모두 통과해 원인을 확인했습니다.
- 테스트와 서버는 고치지 않았습니다. 앞선 동시 요청이 왜 실패를 부르는지는 아직 확인하지 못했습니다.

**review 권한**
- review에는 "코드를 고치지 말라"는 지시만 있었고, 실제로는 `builtin:yolo` 정책으로 `danger-full-access`였습니다.
- 읽기 전용 샌드박스(`{"sandbox":"read-only","approval":"never"}`)로 바꿨습니다. 재현이 필요하면 lead가 대신 실행합니다.

**바꾼 내용 전달**
- 수정 내용이 server → lead → test로 전달되다가 lead에서 빠졌습니다.
- `CLAUDE.md`, `AGENTS.md`에 "바꾼 내용 알리기" 규칙을 넣었습니다. server가 test에게 직접 알리는 경우는 아직 시험하지 못했습니다.

</details>

## 4. 에이전트 팀

사람이 무엇을 만들지 정하고 결과를 검수합니다.

| 역할 | 맡는 일 | 도구 |
| --- | --- | --- |
| lead | 계획, 일 나누기, 결과 통합 | Claude Code |
| test | 구현보다 먼저 테스트 작성 | Claude Code |
| server | 테스트를 통과하도록 구현 | Claude Code |
| review | 결과를 독립적으로 검토 (읽기 전용) | Codex |

```
요구 정의 → 테스트 작성(FAIL) → 구현(PASS) → 리뷰
```

- 에이전트 하나에 다 맡기면 코드 대신 테스트를 고쳐 통과시킬 수 있다고 봤습니다.
- server가 `tests/`를 고치면 훅(`guard_test_dirs.py`)이 막고, 마지막에 테스트 파일 해시(`verify_tests.py check`)를 비교합니다.
- 섹션마다 이슈를 만들고, 단계는 서브 이슈로 나눴습니다. 프롬프트와 결과는 이슈 댓글로 남겼습니다.

## 5. 기술 스택

| 영역 | 기술 |
| --- | --- |
| 서버 | Python 3.12, FastAPI, uvicorn, SQLAlchemy 2, Alembic |
| DB | PostgreSQL 16 (Docker Compose), psycopg 3 |
| 계약, 테스트 | OpenAPI 3.1, pytest, httpx, jsonschema |
| 환경 | uv, Docker |
| AI 에이전트 | OpenRig, Claude Code, Codex |
| 예정 (섹션 4~5) | Nginx, Redis, Kafka, Kubernetes |

<details>
<summary><b>기술 선택 이유</b></summary>

| 결정 | 비교 | 선택 | 이유 |
| --- | --- | --- | --- |
| 좌석 홀드 | `FOR UPDATE` vs 조건부 `UPDATE` | `FOR UPDATE` | 조건부 UPDATE는 기존 만료 테스트에서 실패, 속도 차이는 작음 |
| 홀드 만료 | 청소 작업 vs 읽을 때 계산 | 읽을 때 계산 | 시각 주입만으로 검증, 경계 판단이 한 곳 |
| 테스트 DB | 개발 DB 공유 vs 분리 | `tkt_test` 분리 | 테스트가 지워도 개발 시드 유지 |
| 키 길이 제한 | DB CHECK vs API 검사 | API에서 1~255자 | 쓰기 경로가 API 하나, 마이그레이션 부담 |

</details>

---

<details>
<summary>강의와 다르게 진행하는 부분</summary>

| 항목 | 강의 | 이 저장소 |
| --- | --- | --- |
| 프론트엔드 | 마지막에 간단히 | 아키텍처, 디자인 시스템, 모듈 분리까지 |
| 프롬프트 | 강의 프롬프트 | 범위, 완료 기준, 하지 말 것을 더함 |
| 규칙 문서 | - | 꼭 필요한 것만 짧게, 나머지는 위치만 |
| 보호 장치 | - | 규칙 문서 대신 훅과 검사기로 강제 |
| 작업 범위 | - | 부탁받은 만큼 하고 보고 후 멈춤 |

</details>

<details>
<summary>왜 티켓 예매인가</summary>

- 선착순 쿠폰, 한정 수량 주문, 예약, 결제처럼 여러 사용자가 같은 자원을 동시에 가지려는 상황은 대부분의 서비스에 있습니다.
- 티켓 예매는 이 문제가 한 화면에 모여 있고, 실패하면 결과가 분명히 드러나 공부하기 좋다고 봤습니다.

| 영역 | 다루는 문제 |
| --- | --- |
| 백엔드 | 동시성, 멱등성, 상태 전이(빈 좌석 → 홀드 → 판매), 트래픽 급증 |
| 프론트엔드 | 중복 요청, 낡은 화면 상태, 실패와 재시도, 서버와의 계약 |

**다루지 않는 것**: 실제 카드 결제(모의 결제), 로그인(요청 헤더로 사용자 구분), 여러 지역 서버

</details>

<details>
<summary>폴더 구조</summary>

```text
backend/          FastAPI 서버, 모델, 마이그레이션, 시드
tests/            contract, api, concurrency, capacity 테스트
docs/             PRD, 유저 스토리, openapi.yaml, 결정 기록, 동시성, 트래픽 계산
docs/tasks/       에이전트에게 준 작업 지시서
scripts/          테스트 해시 검사, 스토리 통과표, 트래픽 계산, 홀드 측정
rigs/tkt/         OpenRig 팀 설정, review 권한
.claude/hooks/    server의 테스트 파일 수정을 막는 훅
```

</details>

<details>
<summary>실행 방법</summary>

```bash
docker compose up -d                              # PostgreSQL 16
uv sync
uv run pytest                                     # 전체 테스트
uv run python scripts/capacity.py                 # 트래픽 계산
uv run python scripts/bench_hold.py --runs 10     # 홀드 처리량 측정
python3 scripts/verify_tests.py check             # 테스트 파일 해시 확인
```

</details>
