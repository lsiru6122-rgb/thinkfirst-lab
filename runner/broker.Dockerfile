FROM docker:29-cli AS docker
FROM python:3.11-slim-bookworm

COPY --from=docker /usr/local/bin/docker /usr/local/bin/docker
WORKDIR /opt/thinkfirst
COPY runner/__init__.py runner/broker.py runner/counterexamples.py runner/docker_engine.py ./runner/
COPY problems/catalog.json ./problems/catalog.json
COPY problems/private/cases.json ./problems/private/cases.json
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
CMD ["python", "-m", "runner.broker"]
