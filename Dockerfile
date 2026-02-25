# syntax=docker/dockerfile:1.7
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS base

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# Install system dependencies (needed for giga_support's psycopg2)
RUN apt-get update && apt-get install -y \
    ca-certificates \
    curl \
    git \
    libpq-dev \
    gcc \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy all services and shared package
# shared/ at /app/shared/ so "-e ../shared" resolves correctly from each service dir
COPY giga_support/ /app/giga_support/
COPY agents/ /app/agents/
COPY jobs/ /app/jobs/
COPY shared/ /app/shared/

# Create virtual environments and install dependencies for each service using uv
# The "-e ../shared" in each requirements.txt resolves to /app/shared/
WORKDIR /app/giga_support
RUN \
    set -eu; \
    uv venv venv; \
    uv pip install --python venv/bin/python --no-cache -r requirements.txt

WORKDIR /app/agents
RUN \
    set -eu; \
    uv venv venv; \
    uv pip install --python venv/bin/python --no-cache -r requirements.txt

WORKDIR /app/jobs
RUN --mount=type=secret,id=gh_pat \
    set -eu; \
    uv venv venv; \
    GH_PAT="$(cat /run/secrets/gh_pat 2>/dev/null || true)"; \
    if [ -n "$GH_PAT" ]; then \
      git config --global url."https://x-access-token:${GH_PAT}@github.com/".insteadOf "https://github.com/"; \
    fi; \
    uv pip install --python venv/bin/python --no-cache -r requirements.txt; \
    if [ -n "$GH_PAT" ]; then \
      git config --global --unset-all url."https://x-access-token:${GH_PAT}@github.com/".insteadOf || true; \
    fi

WORKDIR /app

# Make all start scripts executable
RUN chmod +x /app/giga_support/start.sh \
    /app/agents/start.sh \
    /app/agents/start-livekit.sh \
    /app/jobs/start.sh

# Expose port 8000 for all services
EXPOSE 8000

# Default command (will be overridden by Porter)
CMD ["/bin/bash"]

# Local-only target for compose-based offline development.
FROM base AS local-offline
COPY docker/ssl/propelauth-local-ca.pem /usr/local/share/ca-certificates/propelauth-local-ca.crt
RUN update-ca-certificates

# Default target used by builds that do not specify --target.
FROM base AS runtime
