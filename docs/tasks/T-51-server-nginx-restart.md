# T-51 (server) 앱이 꺼진 채 Nginx 재시작 — 구현(PASS)

## 배경
사람이 재현했다. `docker compose stop app2` 뒤 `docker compose restart nginx`를 하면, `[emerg] host not found in upstream "app2:8000"`으로 Nginx 자체가 꺼진다. 그러면 8080 연결이 실패한다.

원인: Nginx는 시작할 때 upstream 이름(app2)을 DNS로 풀어야 하는데, 꺼진 컨테이너는 compose DNS에서 빠진다.

기대 동작은 PRD 13절 "앱이 꺼진 채 Nginx를 다시 켜도"와 US-06 AC-06-7에 적었다.
- Nginx는 떠야 하고, 남은 앱이 받는다.
- app2를 다시 켜면 Nginx 재시작 없이 30초 안에 app2도 다시 받는다. 그동안 5xx가 없어야 한다.

test(T-50)가 `test_us06_ac06_7_nginx_restart_with_app_down`을 썼고, 지금 실패한다(Nginx exited). lead가 해시를 기록했다(17개 파일).

## 할 일
1. `backend/docker/nginx.conf`와, 필요하면 `docker-compose.yml`을 고쳐 위 동작을 만든다.
   - 기존 동작은 그대로 지킨다: 고르게 나누기, 속도 제한, GET 넘기기(5초), POST 다시 보내지 않기(60초 `@write`), 502·503·504 JSON 모양, `X-App-Id`.
   - 방법은 server가 정한다(예: Docker DNS `resolver`와 upstream `server ... resolve`, 또는 다른 방법). 쓰는 Nginx 버전에서 그 기능이 되는지 확인한다.
   - 방법을 바꾸면서 생기는 부작용도 확인한다. 예: 라운드 로빈과 `zone` 공유, `max_fails`, `proxy_next_upstream`, 앱 IP가 바뀔 때의 동작.
2. 테스트는 고치지 않는다. Redis·대기열 같은 다음 장 내용은 넣지 않는다.
3. CLAUDE.md "테스트 실행은 한 번에 한 자리"와 "바꾼 내용 알리기"를 따른다. 자기 확인으로 다 돌린 다음에 test에게 알린다.
4. 통과 기준
   - `uv run pytest` 전체 통과
   - `uv run pytest tests/infra` 통과
   - `uv run pytest tests/concurrency` 3번 연속 통과
   - 사람 재현 순서(stop app2 → restart nginx → curl → start app2 → curl)를 직접 한 번 돌려서 결과를 적는다

## 보고
- 바꾼 줄
- 고친 방법과 이유, 그리고 Nginx 버전에서 그 기능이 되는지 확인한 근거
- 부작용 확인 결과
- 사람 재현 순서의 결과
- 테스트 결과 마지막 줄

끝에 `정한 것: ...`, `원칙 충돌: ...`을 적는다. lead에게 보고하고 멈춘다. 커밋하지 않는다.
