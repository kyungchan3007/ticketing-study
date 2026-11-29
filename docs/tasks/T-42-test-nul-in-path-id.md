# T-42 (test) 주소 아이디의 널 글자 → 404 — 실패(FAIL)

## 배경
사람이 셸에서 확인했다. 주소 안의 아이디에 널 글자(`%00`)가 섞이면 404 대신 500이 난다. 서버 로그: `sqlalchemy.exc.DataError (psycopg.DataError) PostgreSQL text fields cannot contain NUL (0x00) bytes`.
- 좌석 홀드: `POST /performances/P1/seats/A1%00/hold` → 500
- 좌석 조회: `GET /performances/P1%00/seats` → 500
- 예매 요청: `POST /holds/abc%00/confirm` → 500
- 결제 콜백: `POST /payments/abc%00/callback` → 500

사람이 정한 대로 네 곳 모두 404 `NOT_FOUND` `{code, message}`로 답해야 한다. 계약은 `docs/openapi.yaml`이다(네 operation 모두 이미 404를 갖고 있다). PRD 5절 404 줄과 10절, 그리고 다음 AC에 적었다.
- US-02 AC-02-7
- US-03 AC-03-9
- US-04 AC-04-17
- US-05 AC-05-10

## 할 일
1. 새 테스트를 쓴다. 지금은 실패해야 한다. 이름은 `test_us02_ac02_7_...`, `test_us03_ac03_9_...`, `test_us04_ac04_17_...`, `test_us05_ac05_10_...`로 한다.
   - 홀드는 좌석 아이디와 공연 아이디 두 경우를 다 본다. 응답은 404 `NOT_FOUND`이고 `Error` 스키마를 따른다. 좌석은 `AVAILABLE` 그대로다.
   - 좌석 조회는 404 `NOT_FOUND`다.
   - 예매 요청은 올바른 `X-User-Id`와 `Idempotency-Key`로 보낸다(401·400보다 404가 나오는지 보려고). 응답은 404 `NOT_FOUND`이고 예매 줄은 0개다.
   - 콜백은 올바른 본문(`{"result": "SUCCEEDED"}`)으로 보낸다. 응답은 404 `NOT_FOUND`다.
2. **실패 이유를 확인한다.** 널 글자가 실제로 서버까지 가서 500(DataError)이 나는 것이어야 한다. 클라이언트가 주소를 다르게 바꿔 보내서 생긴 다른 이유(400, 클라이언트 예외 등)면 안 된다. 테스트 클라이언트가 500에서 예외를 던지면 응답을 받을 수 있게 맞춘다.
3. 다른 테스트의 기대값은 바꾸지 않는다. `tests/`만 수정하고, 서버 코드는 고치지 않는다. 커밋하지 않는다.

## 보고
- CLAUDE.md 형식의 표
- 바꾼 파일
- FAIL 이유(각 테스트에서 실제로 받은 상태 코드)

끝에 `정한 것: ...`, `원칙 충돌: ...`을 적는다. lead에게 보고하고 멈춘다. lead가 해시를 기록한다.
