# syntax=docker/dockerfile:1
FROM ghcr.io/astral-sh/uv:0.13.9 AS uv
FROM python:3.11-slim-bookworm

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 UV_PYTHON_DOWNLOADS=never
WORKDIR /opt/thinkfirst/backend

COPY backend/pyproject.toml backend/uv.lock ./
RUN --mount=type=bind,from=uv,source=/uv,target=/usr/local/bin/uv uv sync --locked --no-dev --no-cache

COPY backend/app ./app
COPY problems/catalog.json problems/tutor.json ../problems/
COPY problems/private/solutions ../problems/private/solutions
RUN chmod -R a+rX app ../problems && install -d -o 65532 -g 65532 /var/lib/thinkfirst
USER 65532:65532

CMD [".venv/bin/uvicorn", "app.main:app"]
