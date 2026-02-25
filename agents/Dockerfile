FROM python:3.12.6 AS builder

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1
WORKDIR /app


RUN python -m venv venv

# Copy shared to /shared/ so that "-e ../shared" in requirements.txt resolves correctly
# (pip resolves relative paths from the requirements file location: /app/../shared = /shared)
COPY shared/ /shared/
COPY agents/requirements.txt ./
RUN venv/bin/pip install -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu

FROM python:3.12.6-slim AS runtime
WORKDIR /app

# install node and npm for mcp servers (temporary)
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates \
        curl \
        nodejs \
        npm \
        libglib2.0-0 \
    && npm --version \
    && npx --version \
    && rm -rf /var/lib/apt/lists/*

COPY --from=builder /app/venv venv
COPY --from=builder /shared /shared
# Copy agents code (build context is repo root)
COPY agents/ .

# Pre-download plugin dependency files (turn detector models, silero VAD, etc.)
# This avoids runtime downloads from HuggingFace Hub which may fail when network is restricted
RUN venv/bin/python download_plugin_files.py

EXPOSE 8080
CMD ["venv/bin/python3", "main.py"]

FROM runtime AS local-offline
COPY docker/ssl/propelauth-local-ca.pem /usr/local/share/ca-certificates/propelauth-local-ca.crt
RUN update-ca-certificates

# Default target
FROM runtime
