# T-46 (review) 서버 세 대와 Nginx 설정 검토

읽기만 한다. 결과는 자기 화면에 남긴다(lead가 transcript로 읽는다). 돌려 봐야 아는 것은 CLAUDE.md "돌려 봐야 아는 확인"대로 의심되는 경우, 재현 명령, 기대 결과를 적는다(test가 돌린다).

## 반영 내용
- 규칙: PRD 13절, 5절 429 줄
- 인수 조건: `docs/stories/US-06-multi-server.md`
- 계약: `docs/openapi.yaml` 429 `RateLimited`
- 접점: `docs/tasks/api-harness.md` 7절
- 결정: `docs/decisions.md`의 2026-11-30 줄들. [임시 7장] 헤더 없는 요청은 세지 않는다. 넘으면 바로 429. DB는 `tkt_infra`.
- 구현(T-45, server)
  - `docker-compose.yml`
  - `backend/docker/nginx.conf`
  - `backend/docker/Dockerfile`
  - `backend/docker/init-db.sql`
  - `backend/startup.py`(새 파일): DB 생성, 마이그레이션, uvicorn
  - `backend/main.py`: `X-App-Id`
  - `backend/migrations/env.py`: 락
  - `backend/.dockerignore`
- 테스트(T-44, test): `tests/infra/`, `tests/contract/test_openapi.py`의 US-06 두 개

## test 결과 표 (T-45 뒤 test가 돌림)
| 테스트 | 결과 | 상태 코드 분포 | 소요 시간 |
|---|---|---|---|
| ac06_1 spread_over_three_apps | PASS | 200 30건(app1 10, app2 10, app3 10) | 6.11s |
| ac06_2 one_user_flood_gets_429 | PASS | 200 11건, 429 19건(Retry-After 1) | 0.08s |
| ac06_3 reads_continue_when_one_app_stops | PASS | 멈춘 뒤 2xx·app1/app3만, 이후 20건 5xx 없음 | 13.50s |
| ac06_4 [all_apps_up] | PASS | 200 10건, 429 3건 | 0.12s |
| ac06_4 [app2_stopped] | PASS | 200 13건 | 14.13s |

- 전체: 148 passed. lead도 다시 돌려 확인했다. 148 passed, infra 5 passed, concurrency 3번 연속 통과, 해시 17개 일치.
- test가 적은 한계
  - AC-06-4에서 5xx(502)가 한 번도 안 나와서 "5xx를 받으면 같은 키로 재시도" 분기는 실행되지 않았다.
  - AC-06-4는 429를 허용한다.

## 확인할 것
1. **POST를 다시 보내지 않는가.** `proxy_next_upstream error timeout`과 `non_idempotent` 없음이 "앱에 보낸 뒤 실패한 POST는 다시 보내지 않는다"를 실제로 보장하는가. `timeout`에 읽기 시간 초과도 들어가는데, 이것이 GET과 POST에서 각각 어떻게 동작하는가. 연결이 안 돼서 다음 앱으로 가는 POST가 중복 처리될 수 있는가.
2. **넘기기.** `max_fails=1 fail_timeout=10s`, `proxy_connect_timeout 2s`, `tries 3`이 "멈춘 뒤 10초 안에 나머지만 받는다"를 만족하는가. 앱이 연결은 받지만 응답하지 않는 경우(멈춤)는 어떻게 되는가.
3. **속도 제한.**
   - 키, burst, `nodelay`가 맞는가.
   - 429 본문·헤더가 계약과 맞는가(`Content-Type`, `Retry-After`).
   - 헤더 없는 요청을 세지 않는 것이 [임시 7장]과 맞는가.
   - `X-User-Id` 값을 바꿔 가며 보내면 제한을 피할 수 있는데, 이 위험을 결과에 적을지 판단한다.
   - `/nginx-health`가 제한이나 다른 동작에 영향을 주는가.
4. **오류 모양.** Nginx가 직접 내는 502·503·504의 본문이 우리 오류 모양 `{code, message}`인가. 아니면 무엇이 문제인가.
5. **시작 안전성.** `startup.py`의 DB 생성(어드바이저리 락)과 env.py 락이 세 앱이 동시에 떠도 안전한가. `tkt_test`·`tkt_server`를 건드리지 않는가.
6. **`X-App-Id`.** `APP_ID`가 없을 때 기존 동작이 그대로인가. 500 응답에도 붙는가.
7. **테스트가 의미 있는가.** 특히 AC-06-3과 AC-06-4가 의미 있는지 본다. 돌려 봐야 아는 경우는 재현 명령과 기대 결과로 적는다.

## 보고
번호, 심각도(높음·중간·낮음), 내용, 근거(파일:줄), 재현 방법과 기대 결과를 적고, 판정(통과/미통과)을 적는다. 끝에 `정한 것: ...`, `원칙 충돌: ...`을 적는다.
