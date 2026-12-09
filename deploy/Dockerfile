# Backend for a Hugging Face Space: the API and the worker in one container.
# Built from a bundle assembled by deploy/hf_space.py (backend/, data/reference/,
# evals/fixtures/model_answers/, this file, start.sh and the Space README).
FROM python:3.12-slim

# Page rendering and the second, independent reader.
RUN apt-get update \
    && apt-get install -y --no-install-recommends poppler-utils tesseract-ocr \
    && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv

# Spaces run the container as user 1000.
RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user UV_CACHE_DIR=/tmp/uv-cache UV_LINK_MODE=copy
WORKDIR /app

COPY --chown=user backend/ backend/
RUN cd backend && uv sync --locked --no-dev
COPY --chown=user data/reference/ data/reference/
COPY --chown=user evals/fixtures/model_answers/ evals/fixtures/model_answers/
COPY --chown=user start.sh start.sh

# Settings that are not secret. DATABASE_URL, AUTH_JWT_SECRET and GEMINI_API_KEY are set
# as Space secrets and never appear in this repository.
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

EXPOSE 7860
CMD ["sh", "start.sh"]
