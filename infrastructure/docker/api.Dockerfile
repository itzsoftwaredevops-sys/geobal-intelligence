# GEOBAL INTELLIGENCE API — Hardened Python 3.12-slim multi-stage container
# Base image pinned by multi-arch digest (python:3.12.16-slim-bookworm, 2026-12-19)
FROM python:3.12.16-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2 AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /build
COPY services/api/requirements.lock ./requirements.lock
RUN python -m pip install --upgrade "pip==26.3.1" \
    && python -m pip install --prefix=/install --require-hashes --no-deps -r requirements.lock

FROM python:3.12.16-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2 AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

RUN addgroup --system --gid 10001 geobal \
    && adduser --system --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin geobal

WORKDIR /app
COPY --from=builder /install /usr/local
COPY --chown=10001:10001 services/api/alembic.ini ./alembic.ini
COPY --chown=10001:10001 services/api/alembic ./alembic
COPY --chown=10001:10001 services/api/app ./app
COPY --chown=10001:10001 ml ./ml

USER 10001:10001
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/live', timeout=3)" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
