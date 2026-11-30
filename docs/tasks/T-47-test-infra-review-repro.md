# T-47 (test) T-46 리뷰 재현과 테스트 — 실패(FAIL)

CLAUDE.md의 "돌려 봐야 아는 확인" 단계다. review(T-46)가 적은 재현을 먼저 돌려서 표로 정리한다. 기대와 다르게 나오면(결함) 테스트를 먼저 쓴다.

## 배경 (review T-46, 판정 미통과)
- **지적 1(중간)**: Nginx가 직접 내는 502·503·504의 본문이 우리 오류 모양이 아니라 HTML이다.
  - 사람 결정: 상태 코드는 그대로 두고, 본문은 `{code: INTERNAL_ERROR, message}`, `Content-Type: application/json`이다.
  - 반영한 문서: PRD 5절 표, 13절, 10절. openapi는 다섯 operation 모두에 502·503·504 `GatewayError`를 붙였다. US-06 AC-06-5.
- **지적 2(중간)**: 연결은 받지만 응답하지 않는 앱이 있으면 GET이 약 60초 걸릴 수 있다. Nginx에 `proxy_read_timeout`이 없어서 기본값 60초가 적용되기 때문이다. AC-06-3은 `stop`(연결 거부)만 본다.
  - 기대: GET 한 건은 10초 안에 다른 앱의 응답으로 끝난다. PRD 13절, US-06 AC-06-6에 적었다.
- 지적 3·4(낮음)는 이번에 테스트로 옮기지 않는다.

## 할 일
1. **먼저 재현해서 표로 적는다.** 끝나면 앱을 원래대로 되돌린다.
   - R1(지적 1): `docker compose stop app1 app2 app3` → `curl -i http://127.0.0.1:8080/performances` → `docker compose start app1 app2 app3`. 상태 코드, `Content-Type`, 본문 앞부분을 적는다.
   - R2(지적 2): `docker compose pause app2` → 좌석맵 또는 `/performances` 조회 6건을 차례로 보내며 건마다 시간과 `X-App-Id`를 잰다 → `docker compose unpause app2`.
2. **기대와 다르면 새 테스트를 쓴다.** 지금은 실패해야 한다.
   - `test_us06_ac06_5_...`
   - `test_us06_ac06_6_...`
   - 계약 테스트: 다섯 operation에 502·503·504 `GatewayError`가 있는지, 그 예시 code가 `INTERNAL_ERROR`인지
   - 실패하든 성공하든 끝나면 앱을 원래대로 되돌린다(start·unpause, 그리고 받을 수 있을 때까지 대기).
3. **실패 이유를 확인한다.** 기능이 없어서 실패해야 한다. 예상은 AC-06-5가 HTML이라서, AC-06-6이 10초를 넘어서다. 계약 테스트는 문서를 이미 고쳤으니 통과해도 된다.
4. 다른 테스트는 바꾸지 않는다. `tests/`만 수정하고, 서버·compose·nginx는 고치지 않는다. 커밋하지 않는다. "테스트 실행은 한 번에 한 자리"를 지킨다.

## 보고
- 재현 표(R1, R2)
- CLAUDE.md 형식의 테스트 표
- 바꾼 파일
- FAIL 이유
- 전체 `uv run pytest` 마지막 줄

끝에 `정한 것: ...`, `원칙 충돌: ...`을 적는다. lead에게 보고하고 멈춘다. lead가 해시를 기록한다.
