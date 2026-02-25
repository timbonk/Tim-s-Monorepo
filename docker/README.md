# Local Docker Compose Stack

Docker Compose runs all services in isolated containers with mocked external deps and internal networking for hermetic E2E/CI.

## Services

Core app services:
- `frontend`
- `giga-support`
- `agents-api`
- `agents-livekit-worker`
- `jobs-api`
- `analytics-service`

Infra + mocks:
- `postgres`
- `redis`
- `elasticsearch`
- `livekit-server`
- `otel-collector`
- `propelauth-mock` + `propelauth-mock-tls`
- `twilio-mock`
- `betterstack-mock`
- `reducto-mock`

## Quick Start

```bash
cp .env.compose.local.example .env.compose.local
# set GH_PAT and NPM_TOKEN in .env.compose.local
set -a && source .env.compose.local && set +a
docker compose up -d --build
```

## Access

- Host-exposed:
  - `http://localhost:3000` (`frontend`)
  - `http://localhost:4010` (`propelauth-mock`)
  - `http://localhost:8000` (`giga-support`)
  - `http://localhost:8080` (`agents-api`)
- All other services: internal-only

## Notes

- Base env lives in `.env.compose`; secrets overrides go in `.env.compose.local` (gitignored).
- Build secrets `GH_PAT` and `NPM_TOKEN` must be exported before `docker compose ... --build`.
- ENV=local reads env vars first, fallback to AWS.

## Run Frontend E2E Container

```bash
docker compose -f docker-compose.yml -f docker-compose.e2e.yml up --build --abort-on-container-exit --exit-code-from playwright-e2e playwright-e2e
```

This runs a containerized Playwright E2E check against `/dashboard` and exits with the Playwright container's status code.
The e2e override file loads `.env.compose.e2e` for backend env vars and sets the frontend build arg `FRONTEND_ENV_FILE=.env.compose.e2e`.
