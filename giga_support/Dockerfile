FROM python:3.12.6 AS builder

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy
WORKDIR /app

RUN uv venv --python /usr/local/bin/python3 venv

# Copy shared to /shared/ so that "-e ../shared" in requirements.txt resolves correctly
# (pip resolves relative paths from the requirements file location: /app/../shared = /shared)
COPY shared/ /shared/
COPY giga_support/requirements.txt ./
RUN uv pip install --python venv/bin/python -r requirements.txt

FROM python:3.12.6-slim AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1
WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY --from=builder /app/venv venv
COPY --from=builder /shared /shared
COPY giga_support/ .

EXPOSE 8000

FROM runtime
