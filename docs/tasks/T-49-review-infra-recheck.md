# T-49 (review) T-46 지적 반영 재확인

읽기만 한다. 결과는 자기 화면에 남긴다(lead가 transcript로 읽는다). 돌려 봐야 아는 것은 재현 명령과 기대 결과로 적는다.

## 반영 내용
- **지적 1(Nginx 오류 HTML)**: 사람이 정했다. 상태 코드는 그대로 두고, 본문은 `{code: INTERNAL_ERROR, message}`, `application/json`이다.
  - 문서: PRD 5·10·13절, openapi `GatewayError`(다섯 operation × 502·503·504), US-06 AC-06-5
  - 구현(T-48): `backend/docker/nginx.conf`에 `@gateway_502`·`@gateway_503`·`@gateway_504`를 두었다. `proxy_intercept_errors`는 쓰지 않는다(앱이 낸 오류는 그대로).
- **지적 2(응답 없는 앱 60초)**: PRD 13절, US-06 AC-06-6
  - 구현(T-48): GET·HEAD는 `proxy_read_timeout 5s`, `send 5s`, `connect 2s`다.
  - POST 등 비읽기 메서드는 `'/'`에서 418로 돌려 `@write`로 보낸다. `@write`는 `read·send 60s`이고, 속도 제한은 `@write`에서 한 번만 센다.
  - 이유(server): POST는 잠금 대기·DB 풀 대기(최대 30초)로 정상 요청도 5초를 넘길 수 있다. 5초에서 504로 끊으면 앱은 처리해서 홀드·예매가 생기는데 클라이언트는 실패를 받는 모호함이 생긴다.
  - POST는 그대로 다시 보내지 않는다(`non_idempotent` 없음).
- **지적 3·4(낮음)**: 이번에 고치지 않는다. lead가 decisions.md에 기록한다.

## test 결과 표 (T-47 재현 → T-48 뒤 test가 돌림)
| 재현 | 고치기 전 | 고친 뒤 |
|---|---|---|
| R1: 세 앱 stop → GET | 504 `text/html` | AC-06-5 PASS(JSON, `INTERNAL_ERROR`) |
| R2: app2 pause → GET 6건 | 첫 건 60.05s | AC-06-6 PASS(6건 모두 200, 각 10초 미만) |

| 테스트 | 결과 | 소요 시간 |
|---|---|---|
| ac06_1 ~ ac06_4(5개) | PASS | 6.10 / 0.08 / 13.53 / 0.14 / 13.79s |
| ac06_5 gateway_error_is_common_error_shape | PASS | 18.28s |
| ac06_6 unresponsive_app_does_not_stall_reads | PASS | 17.08s |

lead도 다시 돌려 확인했다. 전체 165 passed, infra 7 passed, concurrency 3번 연속 통과, 해시 17개 일치.

## 확인할 것
1. 지적 1·2가 해결됐는가.
2. 418 → `@write` 분기의 부작용이 있는지 본다.
   - `@write`에도 `proxy_pass`, 헤더, `proxy_next_upstream`, 속도 제한, 502·503·504 오류 모양이 빠짐없이 적용되는가.
   - 속도 제한이 두 번 세이지 않는가.
   - 418이 클라이언트에 새어 나갈 수 있는가.
   - `X-App-Id`는 그대로 가는가.
3. GET 5초와 POST 60초가 PRD 13절("POST는 다시 보내지 않는다", "GET 10초 안")과 맞는가. POST 60초가 너무 긴지도 본다.
4. T-46 판정을 바꿀 새 문제가 있는가.

## 보고
번호, 심각도, 내용, 근거(파일:줄), 재현 방법과 기대 결과를 적고, 지적 1·2 판정(해결/미해결)과 전체 판정을 적는다. 끝에 `정한 것: ...`, `원칙 충돌: ...`을 적는다.
