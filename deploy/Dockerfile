# Backend container: the API and the worker together. Built from the repository root:
#   docker build -f deploy/Dockerfile .
FROM python:3.12-slim

# Page rendering (Poppler) and the second, independent reader (Tesseract).
RUN apt-get update \
    && apt-get install -y --no-install-recommends poppler-utils tesseract-ocr \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir uv==0.13.13

RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user UV_CACHE_DIR=/tmp/uv-cache UV_LINK_MODE=copy
WORKDIR /app

COPY --chown=user backend/ backend/
RUN cd backend && uv sync --locked --no-dev && rm -rf /tmp/uv-cache
COPY --chown=user data/reference/ data/reference/
COPY --chown=user evals/fixtures/model_answers/ evals/fixtures/model_answers/
COPY --chown=user deploy/start.sh start.sh

# Settings that are not secret. DATABASE_URL, AUTH_JWT_SECRET and GEMINI_API_KEY come from
# the host's secret store and never appear in this repository.
ENV ENVIRONMENT=production \
    AUTH_MODE=token \
    DEMO_SIGN_IN=true \
    STORAGE_BACKEND=database \
    SYNTHETIC_VISION_ENABLED=true \
    VISION_CACHE_DIR=/app/evals/fixtures/model_answers \
    GEMINI_MODEL=gemini-flash-lite-latest \
    GEMINI_FALLBACK_MODEL=gemini-3.1-flash-lite \
    MAX_MODEL_PAGES_PER_DAY=100 \
    LOG_JSON=true

EXPOSE 10000
CMD ["sh", "start.sh"]
