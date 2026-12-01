# One image for the API and the queue worker.
#   docker compose up -d          # postgres, redis, api, worker
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH="/opt/venv/bin:$PATH"

COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /usr/local/bin/uv

WORKDIR /app

# Dependencies first, so code changes don't reinstall them.
COPY pyproject.toml uv.lock README.md LICENSE ./
RUN uv sync --frozen --no-dev --extra server --no-install-project

COPY src ./src
COPY examples ./examples
RUN uv sync --frozen --no-dev --extra server

RUN useradd --create-home --uid 10001 diffscore
USER diffscore

EXPOSE 8000
CMD ["uvicorn", "diffscore.api:app", "--host", "0.0.0.0", "--port", "8000"]
