# T-48 (server) T-46 리뷰 반영 — 구현(PASS)

## 배경
review(T-46) 지적 2건을 test(T-47)가 재현했다. 둘 다 결함이었다.
- **R1**: 앱 세 대를 모두 멈추면 504 `text/html`(Nginx 기본 HTML)로 답한다.
- **R2**: `pause app2` 상태에서 첫 GET이 60.05초 걸리고, 그 뒤에는 빠르다. 원인은 `proxy_read_timeout`의 기본값 60초다.

기준이 되는 문서는 다음과 같다.
- PRD 5절 502·503·504 줄, 13절
- US-06 AC-06-5, AC-06-6
- openapi `GatewayError`: 상태 코드는 그대로, 본문 `{code: INTERNAL_ERROR, message}`, `application/json`. 사람이 정했다.

테스트 해시는 lead가 기록했다(17개 파일). 지금 실패하는 테스트는 2개다.
- `test_us06_ac06_5_gateway_error_is_common_error_shape`
- `test_us06_ac06_6_unresponsive_app_does_not_stall_reads`

## 할 일
1. Nginx가 직접 내는 502·503·504는 상태 코드를 그대로 두고, 본문을 공통 오류 모양으로 바꾼다. 요구 사항은 다음과 같다.
   - `Content-Type: application/json`
   - `{"code":"INTERNAL_ERROR","message":"..."}`
   - 앱이 직접 낸 오류 응답(앱의 500 등)은 바꾸지 않는다. 예를 들어 `proxy_intercept_errors`를 켜지 않는다.
2. 응답하지 않는 앱이 있어도 GET 한 건이 10초 안에 다른 앱의 응답으로 끝나게 한다(읽기 시간 초과 등).
   - 그 값이 POST(홀드·예매 요청·콜백)에도 적용되는지 확인한다.
   - 적용된다면, 정상적인 잠금 대기를 504로 끊을 위험이 있는지 판단하고 값과 이유를 보고한다.
   - POST는 시간 초과가 나도 다시 보내지 않는다는 원칙(PRD 13절)은 그대로 지킨다.
3. 테스트는 고치지 않는다. 다른 동작도 바꾸지 않는다.
4. CLAUDE.md "테스트 실행은 한 번에 한 자리"와 "바꾼 내용 알리기"를 따른다. 자기 확인으로 다 돌린 다음에 test에게 알린다.
5. 통과 기준
   - `uv run pytest` 전체 통과
   - `uv run pytest tests/infra` 통과
   - `uv run pytest tests/concurrency` 3번 연속 통과

## 보고
- 바꾼 줄
- 시간 초과 값과 이유. POST에 주는 영향도 적는다.
- 테스트 결과 마지막 줄

끝에 `정한 것: ...`, `원칙 충돌: ...`을 적는다. lead에게 보고하고 멈춘다. 커밋하지 않는다.
