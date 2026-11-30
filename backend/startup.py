"""컨테이너 시작 스크립트: 데이터베이스가 없으면 만들고, 마이그레이션을 적용한 뒤 uvicorn 으로 바꿔 뜬다.

app1~app3 가 동시에 뜨므로 둘 다 어드바이저리 락으로 한 번에 하나씩 한다(마이그레이션은 env.py 가 자체 락을 건다).
init-db.sql 은 볼륨을 처음 만들 때만 돌기 때문에, 이미 있는 볼륨에서도 DB 가 생기도록 여기서 만든다.
"""

import os
import sys

import psycopg
import psycopg.sql
from sqlalchemy.engine import make_url

from backend.db import database_url, migrate

_LOCK_KEY = 7345002


def ensure_database(url: str) -> None:
    target = make_url(url)
    admin = target.set(drivername="postgresql", database=os.environ.get("ADMIN_DATABASE", "tkt"))
    with psycopg.connect(admin.render_as_string(hide_password=False), autocommit=True) as conn:
        conn.execute("SELECT pg_advisory_lock(%s)", (_LOCK_KEY,))
        try:
            exists = conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (target.database,)).fetchone()
            if not exists:
                owner = psycopg.sql.Identifier(target.username)
                name = psycopg.sql.Identifier(target.database)
                conn.execute(psycopg.sql.SQL("CREATE DATABASE {} OWNER {}").format(name, owner))
        finally:
            conn.execute("SELECT pg_advisory_unlock(%s)", (_LOCK_KEY,))


def main() -> None:
    url = database_url()
    ensure_database(url)
    migrate(url)
    port = os.environ.get("PORT", "8000")
    args = [sys.executable, "-m", "uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", port, "--workers", "1"]
    os.execv(sys.executable, args)


if __name__ == "__main__":
    main()
