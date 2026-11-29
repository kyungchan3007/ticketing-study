# T-43 (server) 주소 아이디의 널 글자 → 404 — 구현(PASS)

## 배경
주소 안의 아이디(공연·좌석·홀드·예매)에 널 글자(`%00`)가 섞이면 404 대신 500이 난다. 원인은 `sqlalchemy.exc.DataError (psycopg.DataError) PostgreSQL text fields cannot contain NUL (0x00) bytes`다.

사람이 정한 대로 네 곳 모두 404 `NOT_FOUND` `{code, message}`로 답한다. 근거 문서는 다음과 같다.
- `docs/openapi.yaml`: 네 operation 모두 이미 404를 갖고 있다
- PRD 5절 404 줄, 10절
- US-02 AC-02-7, US-03 AC-03-9, US-04 AC-04-17, US-05 AC-05-10

test(T-42)가 테스트를 썼고, lead가 해시를 기록했다(14개 파일). 지금 실패하는 테스트는 5개이고, 모두 500이 난다.
- `test_us02_ac02_7_nul_in_performance_id_is_not_found`
- `test_us03_ac03_9_nul_in_path_id_is_not_found[nul_in_seat_id]`
- `test_us03_ac03_9_nul_in_path_id_is_not_found[nul_in_performance_id]`
- `test_us04_ac04_17_nul_in_hold_id_is_not_found`
- `test_us05_ac05_10_nul_in_booking_id_is_not_found`

## 할 일
1. `backend/`만 고친다. 널 글자가 섞인 아이디가 DB에 닿기 전에 "없는 아이디"로 보고 404 `NOT_FOUND`를 돌려준다.
2. 기존 검사 순서는 그대로 둔다. 홀드와 예매 요청은 401(사용자) → 400(키) → 404 순서다.
3. 다른 동작은 바꾸지 않는다. DB 마이그레이션은 넣지 않는다.
4. 테스트는 고치지 않는다.
5. 바꾼 뒤에는 CLAUDE.md "바꾼 내용 알리기"대로 test에게 알린다.
6. `uv run pytest` 전체가 통과해야 한다. `uv run pytest tests/concurrency`는 3번 연속 통과해야 한다.

## 보고
- 바꾼 파일과 줄
- 어떤 방식으로 막았는지, 그리고 왜 그 방식인지
- 테스트 결과 마지막 줄

끝에 `정한 것: ...`, `원칙 충돌: ...`을 적는다. lead에게 보고하고 멈춘다. 커밋하지 않는다.
