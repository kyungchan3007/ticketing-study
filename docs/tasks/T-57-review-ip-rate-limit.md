# T-57 (review) 헤더 없는 요청의 접속 주소별 속도 제한 검토

읽기만 한다. 결과는 자기 화면에 남긴다(lead가 transcript로 읽는다). 돌려 봐야 아는 것은 재현 명령과 기대 결과로 적는다.

## 반영 내용
- **사람 결정**([임시 7장]을 바꿈): `X-User-Id`가 있으면 사용자 아이디별로, 없으면(헤더 없는 조회, 결제 콜백) 접속 주소별로 센다. 한도는 같다(초당 5건, burst 10, 넘으면 429 `RATE_LIMITED`와 `Retry-After`). 두 키는 따로 센다.
- **문서(lead)**: PRD 13절, US-06 AC-06-8(새로 씀)과 AC-06-1(헤더 없이 30건을 보내는 방식은 빠짐), openapi `RateLimited` 설명과 `paymentCallback` 429.
- **테스트(T-55, test)**
  - `test_us06_ac06_8_headerless_requests_limited_per_address`를 더했다. 끝에서 3초 기다려 버킷을 비운다.
  - 기존 인프라 테스트: `infra_support.py`의 `seatmap(user=AUTO)`가 호출마다 새 `X-User-Id`를 붙이게 바꿨다. 확인 내용은 그대로다.
  - 계약 테스트: 429를 다섯 operation에서 확인한다.
- **구현(T-56, server)**: `backend/docker/nginx.conf`
  - `map $http_x_user_id $rate_key { "" "ip:$binary_remote_addr"; default "user:$http_x_user_id"; }`
  - `limit_req_zone $rate_key ...`
  - 빈 `X-User-Id`도 헤더 없는 것으로 본다.
  - 호스트에서 보낸 요청은 Nginx에서 172.22.0.1(compose 게이트웨이)로 보인다.

## test 결과 표
| 테스트 | 고치기 전 | 고친 뒤 |
|---|---|---|
| ac06_8 headerless_requests_limited_per_address | FAIL: 200 30건(429 0건) | PASS(429 1건 이상, 2xx 12건 이하) |
| ac06_1 ~ ac06_7(고친 기존 8개) | PASS | PASS |

lead도 다시 돌려 확인했다: 전체 168 passed, infra 9 passed, concurrency 3번 연속 통과, 해시 17개 일치.

## 확인할 것
1. 키 규칙이 결정과 맞는가.
   - 접두어로 두 키가 섞이지 않는가.
   - 공백뿐인 `X-User-Id`나 아주 긴 값은 어떻게 세는가. 앱에서는 401이지만 Nginx에서는 사용자 키가 된다.
   - `/`와 `@write`에서 한 번만 세는가.
2. 결제 콜백이 접속 주소로 세어지는 것의 영향. 모의 결제사가 한 주소에서 콜백을 몰아 보내면 429가 날 수 있는데, 이것이 "돈은 한 번만 반영된다"나 콜백 재시도 흐름에 문제가 되는가. 문제가 된다면 결과에 적는다. 결정을 바꿀지는 사람이 정한다.
3. 기존 테스트를 고친 방식이 테스트의 의미를 약하게 만들지 않았는가(`seatmap` 기본값 변경, AC-06-8 뒤 3초 대기).
4. 그 밖에 바뀐 동작이 없는가: 나누기, 넘기기, POST 다시 보내지 않기, 오류 모양, `X-App-Id`, `resolve`, `/nginx-health`.

## 보고
번호, 심각도, 내용, 근거(파일:줄), 재현 방법과 기대 결과를 적고, 판정(통과/미통과)을 적는다. 끝에 `정한 것: ...`, `원칙 충돌: ...`을 적는다.
