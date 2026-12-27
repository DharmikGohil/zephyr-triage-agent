FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

COPY --from=ghcr.io/astral-sh/uv:0.11 /uv /usr/local/bin/uv

WORKDIR /app

# Dependencies first, so code changes do not invalidate this layer.
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-dev

COPY src ./src
COPY data ./data

RUN useradd --create-home appuser && mkdir -p /app/var && chown appuser /app/var
USER appuser

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONPATH=/app/src \
    APP_ENV=production \
    OMP_NUM_THREADS=1 \
    MALLOC_ARENA_MAX=2

EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn bootstrap.server:app --host 0.0.0.0 --port ${PORT:-8000}"]
