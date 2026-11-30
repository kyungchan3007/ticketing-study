# US-06 서버 세 대와 Nginx

**운영자로서** 앱 서버를 세 대로 늘리고 앞에 Nginx를 두고 싶다. **그래야** 요청이 나뉘고, 한 사용자가 너무 많이 보내도 다른 사용자가 막히지 않고, 앱 하나가 죽어도 서비스가 이어진다. 이때도 좌석은 한 번만 팔리고 돈은 한 번만 반영된다.

구성과 규칙은 [PRD](../PRD.md) 13절을 따른다. 오류 형식은 5절이다. 이 스토리의 테스트는 실제 컨테이너(app1·app2·app3·nginx)에 8080으로 보낸다. 시각은 주입하지 않는다(실제 시각).

## 인수 조건

### AC-06-1 요청이 세 앱에 고르게 나뉜다
- **Given** app1·app2·app3과 nginx가 떠 있다
- **When** 8080으로 좌석맵 조회 30건을 차례로 보낸다(속도 제한에 걸리지 않게 요청마다 다른 사용자로. 헤더 없는 요청은 접속 주소별로 세므로 30건을 헤더 없이 보내면 막힌다)
- **Then** 30건 모두 2xx이고, `X-App-Id`로 세면 세 앱이 모두 받았으며 앱마다 8~12건이다

### AC-06-2 한 사용자가 한꺼번에 많이 보내면 429
- **When** 같은 `X-User-Id`로 좌석맵 조회 30건을 한꺼번에 보낸다
- **Then** 429가 1건 이상 나온다. 2xx는 12건 이하다(초당 5건, burst 10)
- **And** 모든 429는 `Retry-After` 헤더(1 이상의 정수)가 있고 본문은 `{"code": "RATE_LIMITED", "message": <문자열>}`이다
- **And** 그 직후 다른 사용자의 요청은 2xx다(사용자별로 센다)

### AC-06-3 앱 하나가 죽어도 조회는 이어진다
- **Given** 세 앱이 떠 있다
- **When** app2를 멈춘다
- **Then** 멈춘 뒤 10초 안에, 8080으로 보낸 좌석맵 조회가 모두 2xx이고 `X-App-Id`는 `app1`·`app3`뿐이다(이후 연속 요청에서 5xx 없음)
- **And** 테스트가 끝나면 app2를 다시 띄워 둔다

### AC-06-4 POST는 다시 보내지 않고, 같은 키 재시도로 예매는 하나다
- **Given** `u1`이 8080으로 `A1`을 홀드했다
- **When** 같은 `Idempotency-Key`로 예매 요청을 여러 번(차례로, 그리고 동시에) 보낸다. app2를 멈춘 상태를 섞어도 된다
- **Then** 2xx 응답의 `booking_id`는 모두 같고, DB에서 그 홀드의 예매 줄은 1개다
- **And** Nginx 설정은 POST를 다른 앱으로 다시 보내지 않는다(`proxy_next_upstream`에 `non_idempotent`가 없다) — review가 설정으로 확인한다

### AC-06-5 Nginx가 직접 내는 오류도 공통 오류 모양이다 (사람 결정, T-46 지적 1)
- **Given** app1·app2·app3을 모두 멈췄다
- **When** 8080으로 좌석맵을 조회한다
- **Then** 응답은 502·503·504 중 하나이고, `Content-Type`은 `application/json`, 본문은 `{"code": "INTERNAL_ERROR", "message": <문자열>}`이다(HTML이 아니다)
- **And** 테스트가 끝나면 세 앱을 다시 띄워 둔다

### AC-06-6 응답하지 않는 앱이 있어도 조회는 10초 안에 끝난다 (T-46 지적 2)
- **Given** app2가 연결은 받지만 응답하지 않는다(`docker compose pause app2`)
- **When** 8080으로 좌석맵 조회를 6건 차례로 보낸다
- **Then** 6건 모두 2xx이고, 각 요청은 10초 안에 끝나며 `X-App-Id`는 `app1`·`app3`뿐이다
- **And** 테스트가 끝나면 app2를 되살려 둔다(`docker compose unpause app2`)

### AC-06-7 앱 하나가 꺼진 채 Nginx를 다시 켜도 뜨고, 앱이 돌아오면 다시 받는다 (사람 재현)
- **Given** app2를 멈췄다(`docker compose stop app2`)
- **When** Nginx를 다시 시작한다(`docker compose restart nginx`)
- **Then** Nginx가 떠 있고, 8080으로 보낸 좌석맵 조회가 2xx이며 `X-App-Id`는 `app1`·`app3`뿐이다(연결 실패가 아니다)
- **When** app2를 다시 켠다(`docker compose start app2`). Nginx는 다시 시작하지 않는다
- **Then** 일정 시간(30초) 안에 `X-App-Id: app2` 응답이 다시 나오고, 그동안 5xx가 없다
- **And** 테스트가 끝나면 세 앱과 Nginx를 모두 떠 있게 둔다

### AC-06-8 헤더 없는 요청은 접속 주소별로 센다 (사람 결정, [임시 7장]을 바꿈)
- **When** `X-User-Id` 없이 좌석맵 조회 30건을 한꺼번에 보낸다(모두 같은 접속 주소)
- **Then** 429가 1건 이상 나온다. 2xx는 12건 이하다(초당 5건, burst 10)
- **And** 모든 429는 `Retry-After` 헤더(1 이상의 정수)가 있고 본문은 `{"code": "RATE_LIMITED", "message": <문자열>}`이다
- **And** 그 직후 `X-User-Id`가 있는 요청은 2xx다(사용자 아이디와 접속 주소는 따로 센다)

