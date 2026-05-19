# syntax=docker/dockerfile:1.7

FROM python:3.12-alpine AS builder

ENV UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PYTHONDONTWRITEBYTECODE=1

COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv

WORKDIR /build

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project

COPY src/ ./src/
RUN uv sync --frozen --no-editable


FROM python:3.12-alpine AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH=/opt/venv/bin:$PATH

# openssh-client: Ansible's default transport.
# tini: PID 1, reaps zombies from ansible-runner subprocesses.
RUN apk add --no-cache openssh-client tini \
 && addgroup -S -g 1000 roller \
 && adduser -S -u 1000 -G roller -h /home/roller -s /sbin/nologin roller

COPY --from=builder /opt/venv /opt/venv

WORKDIR /app
COPY --chown=roller:roller src/ ./src/

USER roller

ENTRYPOINT ["/sbin/tini", "--"]
CMD ["uvicorn", "roller.main:app", "--host", "0.0.0.0", "--port", "8000"]

HEALTHCHECK --interval=10s --timeout=10s --start-period=15s --retries=5 \
    CMD python -c "import urllib.request,sys; \
sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/hc', timeout=2).status == 200 else 1)"
