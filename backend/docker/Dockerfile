FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app

# 의존성은 루트 pyproject.toml 의 dependencies 와 같다.
RUN pip install --no-cache-dir "alembic>=1.20.1" "fastapi>=0.162.5" "psycopg[binary]>=3.3.9" "sqlalchemy>=2.1.8" "uvicorn>=0.54.0"

COPY . /app/backend

CMD ["python", "-m", "backend.startup"]
