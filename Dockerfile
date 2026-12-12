# TenderIQ Bangladesh: one container that serves the React app and the FastAPI backend
# from the same origin. Used by Render (render.yaml); works with any Docker host.

# ---------- 1) Build the React frontend ----------
FROM node:22-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
# "/" becomes an empty base URL, so the app calls /api/... on its own origin.
ENV VITE_API_BASE_URL=/ \
    VITE_USE_MOCK_API=false
RUN npm run build

# ---------- 2) Python runtime ----------
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Tesseract for OCR of image-only PDF pages; CA certificates for TLS to TiDB Cloud and SMTP.
RUN apt-get update \
 && apt-get install -y --no-install-recommends tesseract-ocr ca-certificates \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app/backend
COPY backend/requirements.txt ./
RUN pip install -r requirements.txt

COPY backend/ ./
COPY --from=web /web/dist /app/frontend/dist

# Non-secret defaults for the hosted service. Secrets are set in the host's dashboard, never here.
ENV ENVIRONMENT=production \
    LOG_JSON=true \
    COOKIE_SECURE=true \
    FRONTEND_DIST_DIR=/app/frontend/dist \
    RUN_WORKER_IN_API=true \
    STORAGE_DIR=/tmp/tenderiq-storage \
    MYSQL_SSL_CA=/etc/ssl/certs/ca-certificates.crt \
    DB_POOL_SIZE=3 \
    DB_MAX_OVERFLOW=2 \
    ML_MODEL_SHA256=88b8e60f2c849b07f317ea27f8b8b87042c37b7f5659660548d8112639093b69

RUN useradd --create-home --uid 10001 appuser \
 && mkdir -p /tmp/tenderiq-storage \
 && chown appuser /tmp/tenderiq-storage
USER appuser

EXPOSE 10000
# Apply any pending migrations, then start one Uvicorn process (fits the 512 MB free plan).
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.asgi:app --host 0.0.0.0 --port ${PORT:-10000} --proxy-headers --forwarded-allow-ips='*'"]
