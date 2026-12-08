FROM ghcr.io/astral-sh/uv:0.13.9 AS uv
FROM python:3.11-slim-bookworm

COPY --from=uv /uv /usr/local/bin/uv
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 UV_PYTHON_DOWNLOADS=never
WORKDIR /opt/thinkfirst/backend

COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --locked --no-dev --no-cache

COPY backend/app ./app
COPY problems/catalog.json ../problems/catalog.json
RUN chmod -R a+rX app ../problems
USER 65532:65532
EXPOSE 8010

CMD [".venv/bin/uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8010"]
