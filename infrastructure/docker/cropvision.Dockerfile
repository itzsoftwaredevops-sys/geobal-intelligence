# GEOBAL CropVision Inference Service — CPU-compatible Python 3.12-slim container
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app

RUN addgroup --system geobal && adduser --system --ingroup geobal geobal

WORKDIR /app
RUN python -m pip install --upgrade pip \
    && python -m pip install "fastapi>=0.115.0,<1.0.0" "uvicorn>=0.32.0,<1.0.0" \
       "httpx>=0.28.0,<1.0.0" "pillow>=11.0.0,<13.0.0" "python-multipart>=0.0.18,<1.0.0"

COPY ml ./ml
COPY services/cropvision/app ./app

USER geobal
EXPOSE 8001

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8001/health/live', timeout=3)" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]
