# T-54 (server) Nginx 이미지 버전 고정 — review T-52 지적 1

## 배경
review T-52 지적 1(낮음)이다. `backend/docker/nginx.conf`의 `resolve`는 오픈소스 Nginx 1.27.3부터 되는 기능이다. 그런데 `docker-compose.yml`은 버전이 바뀌는 태그 `nginx:1.27-alpine`을 쓴다. 이 태그로 예전 이미지가 캐시된 환경에서는 Nginx가 설정 오류로 뜨지 않을 수 있다.

## 할 일
1. `docker-compose.yml`의 nginx 이미지를 `nginx:1.27.5-alpine`(지금 검증한 버전)으로 고정한다. 다른 줄은 바꾸지 않는다.
2. nginx를 새 태그로 다시 띄우고 `nginx -t`가 통과하는지 확인한다.
3. 테스트는 고치지 않는다.
4. CLAUDE.md "테스트 실행은 한 번에 한 자리"와 "바꾼 내용 알리기"를 따른다. 자기 확인으로 `uv run pytest tests/infra`를 다 돌린 다음에 test에게 알린다.

## 보고
- 바꾼 줄
- `nginx -t` 결과
- 테스트 결과 마지막 줄

끝에 `정한 것: ...`, `원칙 충돌: ...`을 적는다. lead에게 보고하고 멈춘다. 커밋하지 않는다.
