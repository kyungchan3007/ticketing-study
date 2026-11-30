# T-53 (test) review T-52 지적 2 재현 — 세 앱이 모두 꺼진 채 Nginx 재시작

CLAUDE.md "돌려 봐야 아는 확인" 단계다. review가 적은 재현을 그대로 돌려 표로 보고한다. 이번에는 pytest가 아니라 셸 명령으로 돌린다.

## 재현 (review T-52 지적 2, 낮음)
```
docker compose stop app1 app2 app3
docker compose restart nginx
docker compose ps nginx
curl -i http://127.0.0.1:8080/performances
docker compose start app1 app2 app3
```
그다음 Nginx를 다시 시작하지 않은 채로 8080에서 세 앱의 `X-App-Id`가 모두 보이는지 확인한다(최대 30초).

기대 결과는 세 가지다.
- Nginx가 running·healthy다.
- 조회는 502·503·504 중 하나이고, 본문은 `application/json` `INTERNAL_ERROR`다.
- 앱을 다시 켜면 Nginx 재시작 없이 세 앱이 다시 응답한다.

## 할 일
1. 위 순서를 돌리고 단계별 결과를 표로 적는다: Nginx 상태, 상태 코드, `Content-Type`, 본문 앞부분, 세 앱이 돌아오기까지 걸린 시간.
2. 기대와 다르면 거기서 멈추고 보고한다. 테스트를 쓸지는 lead가 정한다. 기대대로면 테스트는 쓰지 않는다.
3. 끝나면 다섯 서비스를 모두 떠 있게 둔다. 파일은 바꾸지 않는다. 커밋하지 않는다.

## 보고
- 재현 표
- 기대와 같은지 여부

끝에 `정한 것: ...`, `원칙 충돌: ...`을 적는다. lead에게 보고하고 멈춘다.
