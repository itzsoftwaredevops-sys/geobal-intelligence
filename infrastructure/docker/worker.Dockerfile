# GEOBAL INTELLIGENCE Background Worker — Python 3.12-slim container
FROM python:3.12-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /build
COPY services/api/requirements.txt services/api/requirements-docker.txt ./
RUN python -m pip install --upgrade pip \
    && python -m pip install --prefix=/install -r requirements-docker.txt

FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

RUN addgroup --system geobal && adduser --system --ingroup geobal geobal

WORKDIR /app
COPY --from=builder /install /usr/local
COPY services/api/app ./app

USER geobal
CMD ["python", "-m", "app.worker"]
