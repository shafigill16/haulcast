FROM --platform=$BUILDPLATFORM node:24-alpine AS frontend
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.13-slim
COPY --from=ghcr.io/astral-sh/uv:0.11.7 /uv /usr/local/bin/uv
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PATH="/app/.venv/bin:$PATH" DEBUG=0 FRONTEND_DIR=/app/dist
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-cache --compile-bytecode
COPY backend/ ./
COPY --from=frontend /app/dist ./dist
USER nobody
EXPOSE 8000
# One process, so every request shares the forecast cache and the rate limits. Threads do the waiting.
CMD ["gunicorn", "config.wsgi", "--bind", "0.0.0.0:8000", "--worker-tmp-dir", "/dev/shm", \
     "--threads", "8", "--timeout", "90", "--no-control-socket"]
