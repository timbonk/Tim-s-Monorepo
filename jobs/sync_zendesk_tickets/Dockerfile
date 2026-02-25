FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy shared package so "-e ../shared" in requirements.txt resolves to /shared
COPY shared/ /shared/

# Copy requirements and install dependencies
COPY jobs/requirements.txt ./
RUN grep -v "giga-sdk" requirements.txt > requirements-filtered.txt \
    && pip install -r requirements-filtered.txt

# Copy the zendesk sync job code
COPY jobs/sync_zendesk_tickets/ ./sync_zendesk_tickets/

CMD ["python3", "-m", "sync_zendesk_tickets.main"]
