# T-52 (review) 앱이 꺼진 채 Nginx 재시작 수정 검토

읽기만 한다. 결과는 자기 화면에 남긴다(lead가 transcript로 읽는다). 돌려 봐야 아는 것은 재현 명령과 기대 결과로 적는다.

## 반영 내용
- **결함(사람 재현)**: `stop app2` → `restart nginx`를 하면 `[emerg] host not found in upstream "app2:8000"`으로 Nginx가 꺼지고 8080 연결이 실패한다.
- **문서**: PRD 13절 "앱이 꺼진 채 Nginx를 다시 켜도", US-06 AC-06-7. Nginx는 떠서 남은 앱이 받고, app2를 다시 켜면 Nginx 재시작 없이 30초 안에 다시 받는다. 그동안 5xx는 없어야 한다.
- **테스트(T-50)**: `tests/infra/test_us06_multi_server.py`의 `test_us06_ac06_7_nginx_restart_with_app_down`.
- **구현(T-51)**: `backend/docker/nginx.conf`만 바꿨다.
  - `resolver 127.0.0.11 valid=2s ipv6=off`를 더했다.
  - upstream 세 서버에 `resolve`를 붙였다(`zone apps`는 원래 있었다).
  - server의 근거: 오픈소스 Nginx는 1.27.3부터 `resolve`를 쓸 수 있고, 이미지는 `nginx:1.27-alpine`(실제 1.27.5)이다.
  - 앱이 꺼져 있는 동안 `could not be resolved` [error] 로그가 반복된다.

## test 결과 표
| 테스트 | 고치기 전 | 고친 뒤 |
|---|---|---|
| ac06_7 nginx_restart_with_app_down | FAIL: 15초 동안 ConnectError, nginx exited, 로그 `host not found in upstream "app2:8000"` | PASS 12.94s(재시작 뒤 2xx·app1/app3만, app2 복귀 중 5xx 없음) |

- server의 사람 재현 순서 결과: Nginx가 healthy로 떴다. curl 9건 모두 200(app1 5건, app3 4건)이었고, app2를 start하니 2초 안에 app2가 다시 응답했다.
- lead도 다시 돌려 확인했다: 전체 166 passed, infra 8 passed, concurrency 3번 연속 통과, 해시 17개 일치.

## 확인할 것
1. 결함이 해결됐는가. 다음 경우도 같은지 본다.
   - app1이나 app3이 꺼진 경우
   - 두 앱이 꺼진 경우
   - 세 앱이 모두 꺼진 채 Nginx를 다시 켜는 경우(Nginx가 뜨고 502·503·504 JSON을 주는가)
2. `resolve`·`resolver` 때문에 기존 동작이 바뀌지 않았는가: 라운드 로빈과 zone, `max_fails`, GET 넘기기(5초), POST 다시 보내지 않기(`@write`), 429, 오류 모양, `X-App-Id`, `/nginx-health`, healthcheck.
3. 버전 의존: 이미지 태그 `nginx:1.27-alpine`이 앞으로 1.27.3 미만으로 받아질 위험이 없는가. 버전을 더 고정해야 하는가.
4. `valid=2s`와 반복 오류 로그가 운영상 문제인가.
5. 테스트(AC-06-7)가 의미 있는가.

## 보고
번호, 심각도, 내용, 근거(파일:줄), 재현 방법과 기대 결과를 적고, 판정(통과/미통과)을 적는다. 끝에 `정한 것: ...`, `원칙 충돌: ...`을 적는다.
