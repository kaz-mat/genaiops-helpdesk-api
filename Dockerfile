# アプリと、動かすための環境を1つの箱（イメージ）にまとめる
FROM python:3.14-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv
WORKDIR /app
ENV UV_NO_DEV=1
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY app ./app
# API キーなどの秘密は、イメージに入れず、動かすときに外から渡す（docker run --env-file .env）
CMD ["uv", "run", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
