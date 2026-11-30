# T-50 (test) 앱이 꺼진 채 Nginx 재시작 — 실패(FAIL)

## 배경 (사람 재현)
1. `docker compose stop app2`
2. `docker compose restart nginx`
3. Nginx 로그에 `[emerg] host not found in upstream "app2:8000"`이 찍히고 Nginx 자체가 꺼진다.
4. `curl localhost:8080/performances`는 연결에 실패한다(`[000]`).

기대 동작: 앱 하나가 꺼진 채 Nginx를 다시 켜도 Nginx는 떠야 하고, 남은 앱이 계속 받는다. 꺼졌던 앱을 다시 켜면 Nginx 재시작 없이 그 앱도 다시 받는다. 문서는 PRD 13절 "앱이 꺼진 채 Nginx를 다시 켜도"와 US-06 AC-06-7이다.

## 할 일
1. `tests/infra/`에 `test_us06_ac06_7_...`을 쓴다. 지금은 실패해야 한다.
   - app2를 stop하고 nginx를 restart한다.
   - 8080 좌석맵 조회가 2xx이고 `X-App-Id`가 `app1`·`app3`뿐이어야 한다.
     - Nginx가 받을 수 있게 될 때까지 짧게 기다린다. 기다리는 시간은 정해서 적는다.
     - Nginx가 꺼져 있거나 연결이 실패하면 그 내용을 메시지에 적고 실패한다.
   - app2를 start한다. Nginx는 다시 시작하지 않는다.
   - 30초 안에 `X-App-Id: app2`가 다시 나와야 하고, 그동안 5xx가 없어야 한다.
   - 실패하든 성공하든 끝나면 app2와 nginx를 다시 띄우고, 세 앱이 모두 보일 때까지 기다린다. Nginx가 꺼진 채로 남지 않게 한다.
2. **실패 이유를 확인한다.** 사람 재현처럼 Nginx가 뜨지 못해서 실패해야 한다. 테스트 실수로 실패하면 안 된다.
3. 다른 테스트는 바꾸지 않는다. `tests/`만 수정하고, 서버·compose·nginx는 고치지 않는다. 커밋하지 않는다. "테스트 실행은 한 번에 한 자리"를 지킨다.

## 보고
- CLAUDE.md 형식의 표
- 바꾼 파일
- FAIL 이유(실제 오류, Nginx 로그 한 줄)
- 전체 `uv run pytest` 마지막 줄

끝에 `정한 것: ...`, `원칙 충돌: ...`을 적는다. lead에게 보고하고 멈춘다. lead가 해시를 기록한다.
