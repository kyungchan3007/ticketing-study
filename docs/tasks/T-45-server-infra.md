# T-45 (server) 서버 세 대와 Nginx — 구현(PASS)

## 배경
7장에서는 같은 이미지로 앱 세 대(app1·app2·app3)를 띄우고, 앞에 Nginx를 두어 8080 하나로 받는다. 무엇을 따를지는 다음 문서에 적었다.
- 규칙: PRD 13절, 5절 429 줄
- 인수 조건: `docs/stories/US-06-multi-server.md`
- 계약: `docs/openapi.yaml`의 429 `RateLimited`(`Retry-After` 헤더, `RATE_LIMITED`)
- 접점: `docs/tasks/api-harness.md` 7절

test(T-44)가 `tests/infra/`를 썼고, lead가 해시를 기록했다(17개 파일). 지금 실패하는 테스트는 5개이고, 이유는 모두 "compose에 app1~3·nginx가 없다"다.

## 맡기는 범위
- `backend/` 전체를 맡는다. Dockerfile과 Nginx 설정은 `backend/docker/` 아래에 둔다.
- 루트 `docker-compose.yml`도 이번에는 server가 고친다. lead가 맡겼고, 3장에서 server가 만든 파일이다.

## 할 일
1. **compose**: `postgres`(지금 그대로), `app1`·`app2`·`app3`(같은 이미지), `nginx`를 둔다.
   - Nginx만 호스트 `127.0.0.1:8080`(또는 8080)을 연다. 앱 컨테이너는 호스트 포트를 열지 않는다.
   - `docker compose up -d --build --wait`가 다섯 서비스를 모두 healthy로 띄워야 한다. 앱과 Nginx에 healthcheck를 둔다.
   - 기존처럼 `docker compose up -d --wait postgres`만 띄우는 방식도 계속 되어야 한다.
2. **앱**: 환경변수 `APP_ID`를 읽어 모든 응답(오류 포함)에 `X-App-Id: <APP_ID>`를 붙인다. `APP_ID`가 없으면 헤더를 붙이지 않는다. 기존 API 테스트에 영향이 없어야 한다.
3. **DB**: 세 앱은 `tkt_infra`를 쓴다.
   - 이미 있는 볼륨에서도 `tkt_infra`가 생겨야 한다(`init-db.sql`은 볼륨을 처음 만들 때만 돈다).
   - 마이그레이션은 앱이 뜰 때 하든 따로 하든 정하되, 세 앱이 동시에 떠도 안전해야 한다.
4. **Nginx**
   - 세 앱에 라운드 로빈으로 나눈다. Nginx 작업 프로세스가 여럿이어도 고르게 나뉘게 한다(예: upstream `zone`).
   - 속도 제한: `X-User-Id`별 초당 5건, burst 10, 넘으면 바로 429(`nodelay`). 헤더가 없는 요청은 세지 않는다.
   - 429 응답은 본문이 `{"code":"RATE_LIMITED","message":"..."}`이고 `Content-Type: application/json`, `Retry-After`(1 이상의 정수)를 붙인다.
   - 앱 하나가 죽으면 GET은 다른 앱으로 넘긴다(`proxy_next_upstream`). 멈춘 뒤 10초 안에 나머지 두 앱만 받아야 한다.
   - POST는 앱에 보낸 뒤 실패하면 다시 보내지 않는다. `non_idempotent`를 쓰지 않는다. 연결 자체가 안 된 경우(요청을 보내지 못한 경우)에만 다음 앱으로 가는 것은 Nginx 기본 동작이니 그대로 둬도 된다. 그렇다면 보고에 적는다.
   - 앱의 `X-App-Id`가 클라이언트까지 그대로 가게 한다.
5. 테스트는 고치지 않는다. 다른 동작도 바꾸지 않는다. Redis·대기열 같은 다음 장 내용은 넣지 않는다.
6. 끝나면 CLAUDE.md "바꾼 내용 알리기"와 "테스트 실행은 한 번에 한 자리"를 따른다. 자기 확인으로 다 돌린 다음에 test에게 알린다.
7. 통과 기준
   - `uv run pytest` 전체 통과
   - `uv run pytest tests/infra` 통과
   - `uv run pytest tests/concurrency` 3번 연속 통과

## 보고
- 바꾼 파일과 핵심 설정
- 속도 제한, 다른 앱으로 넘기기, POST를 다시 보내지 않기를 각각 어떻게 했는지
- `tkt_infra`를 어떻게 만드는지
- 테스트 결과 마지막 줄

끝에 `정한 것: ...`, `원칙 충돌: ...`을 적는다. lead에게 보고하고 멈춘다. 커밋하지 않는다.
