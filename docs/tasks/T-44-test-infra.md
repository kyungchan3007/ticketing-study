# T-44 (test) 서버 세 대와 Nginx — 실패(FAIL)

## 배경
7장에서는 같은 이미지로 앱 세 대(app1·app2·app3)를 띄우고, 앞에 Nginx를 두어 8080 하나로 받는다. 무엇을 따를지는 다음 문서에 적었다.
- 규칙: PRD 13절, 5절 429 줄
- 인수 조건: `docs/stories/US-06-multi-server.md` AC-06-1~4
- 계약: `docs/openapi.yaml`의 429 `RateLimited`, `RATE_LIMITED`
- 접점: `docs/tasks/api-harness.md` 7절(서비스 이름, 8080, `APP_ID`→`X-App-Id`, DB `tkt_infra`, app2 멈추기·다시 띄우기)

## 할 일
1. `tests/infra/`에 확인 테스트를 쓴다. 지금은 실패해야 한다. 이름은 `test_us06_ac06_1_...` ~ `test_us06_ac06_4_...`로 한다.
   - **AC-06-1**: 좌석맵 조회 30건을 차례로 보낸다. 30건 모두 2xx이고, `X-App-Id`로 세면 세 앱이 다 받았고 앱마다 8~12건이어야 한다. 속도 제한에 걸리지 않게 `X-User-Id` 없이 보내거나 요청마다 다른 사용자로 보낸다.
   - **AC-06-2**: 같은 `X-User-Id`로 30건을 한꺼번에 보낸다. 다음을 확인한다.
     - 429가 1건 이상이고 2xx는 12건 이하다.
     - 모든 429에 `Retry-After`(1 이상의 정수)가 있고, 본문은 `Error` 스키마이며 `code`가 `RATE_LIMITED`다.
     - 그 직후 다른 사용자의 요청은 2xx다.
   - **AC-06-3**: app2를 멈춘다. 멈춘 뒤 10초 안에 좌석맵 조회가 모두 2xx이고 `X-App-Id`가 `app1`·`app3`뿐인 상태가 되어야 한다. 그 뒤 연속 요청(예: 20건)에서도 5xx가 없어야 한다. 끝나면(실패해도) app2를 다시 띄우고, 받을 수 있을 때까지 기다린다.
   - **AC-06-4**: `u1`이 8080으로 홀드한다. 그다음 같은 `Idempotency-Key`로 예매 요청을 차례로 3번, 동시에 10번 보낸다. app2를 멈춘 상태로 보내는 경우를 섞어도 된다.
     - 받은 2xx의 `booking_id`가 모두 같아야 한다.
     - DB(`tkt_infra`)에서 그 홀드의 예매 줄이 1개여야 한다.
     - 5xx(Nginx 502 포함)를 받은 요청이 있으면, 그 키로 다시 보냈을 때 같은 `booking_id`가 나와야 한다.
2. **준비 fixture**
   - `docker compose up -d --build --wait`로 다섯 서비스를 띄운다. `uv run pytest` 한 명령으로 돌게 하려는 것이다.
   - `tkt_infra`는 테스트마다 `backend.seed.reset`으로 다시 준비한다.
   - docker를 쓸 수 없거나 서비스가 안 뜨면, 건너뛰지(skip) 말고 실패하게 한다. 이유를 메시지에 적는다.
   - 속도 제한이 테스트 사이에 남지 않게 사용자 이름을 테스트마다 다르게 쓴다.
3. 계약 테스트(`tests/contract`)에서 다음 두 가지를 확인한다.
   - 429 `RateLimited` 응답이 `Retry-After` 헤더와 `Error` 스키마를 갖는다.
   - `RATE_LIMITED`가 enum에 있다.
4. **실패 이유를 확인한다.** 지금은 "기능이 없어서" 실패해야 한다. 예를 들어 compose에 app1~3·nginx가 없어서 fixture가 실패하는 경우다. 테스트 자체의 실수로 실패하면 안 된다. 계약 테스트는 이미 문서를 고쳤으니 통과해도 된다. 통과하면 그렇다고 적는다.
5. 다른 테스트는 바꾸지 않는다. `tests/`만 수정하고, 서버 코드와 compose는 고치지 않는다. 커밋하지 않는다.
6. CLAUDE.md "테스트 실행은 한 번에 한 자리"를 지킨다.

## 보고
- CLAUDE.md 형식의 표
- 바꾼 파일
- FAIL 이유(각 테스트에서 실제로 난 오류)
- 전체 `uv run pytest` 결과 마지막 줄

끝에 `정한 것: ...`, `원칙 충돌: ...`을 적는다. lead에게 보고하고 멈춘다. lead가 해시를 기록한다.
