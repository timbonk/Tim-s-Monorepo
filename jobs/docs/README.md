# Jobs Service Documentation

This directory contains documentation for the Jobs service Modal app, which handles background job execution for the platform.

## Overview

The Jobs service is a Modal app that provides REST endpoints for:
- **Document Ingestion**: Indexing knowledge base documents with embeddings
- **Session Analysis**: Analyzing conversation sessions
- **Backfill Operations**: Reprocessing historical data
- **Signal Detection**: Analyzing patterns in conversation data
- And more...

## Key Documentation

### [BACKFILL_OPERATIONS.md](./BACKFILL_OPERATIONS.md)
Comprehensive guide for two backfill operations:
- **Session Analysis Backfill** - Run session analysis on conversations missing this field
- **Post Conversation Code (PCC) Backfill** - Re-execute post conversation code on historical conversations

**Use this when**:
- Session analysis service was down and you need to catch up
- You need to re-execute PCC with updated logic
- You're recovering from a data pipeline failure

### Endpoints

Both backfill operations are accessible via:
- **Dev**: `https://gigaml-dev--jobs-fastapi-app.modal.run`
- **Production**: `https://gigaml--jobs-fastapi-app.modal.run`

## Quick Links

### Session Analysis Backfill
- **Endpoint**: `POST /backfill_session_analysis`
- **Use Case**: Backfill missing session analysis field
- **Docs**: See [BACKFILL_OPERATIONS.md](./BACKFILL_OPERATIONS.md#session-analysis-backfill)

### Post Conversation Code Backfill
- **Endpoint**: `POST /backfill_pcc`
- **Use Case**: Re-execute post conversation code
- **Docs**: See [BACKFILL_OPERATIONS.md](./BACKFILL_OPERATIONS.md#post-conversation-code-pcc-backfill)

## Common Tasks

### Running a Quick Test Backfill
See the "Scenario 4: Use Defaults" example in BACKFILL_OPERATIONS.md

### Monitoring Job Progress
Check the Job Status endpoint or Modal dashboard:
- Dev: https://modal.com/apps/gigaml-dev/session-analysis
- Prod: https://modal.com/apps/gigaml/session-analysis

### Recovering from Service Outage
See "Scenario 1: Backfill Last 10 Hours" in BACKFILL_OPERATIONS.md

## Deployment

For deployment instructions, see the main [Services README](../README.md#services-codebase-guide).

To deploy the session-analysis app with backfill updates:
```bash
cd /Users/khang/services/jobs
ENV=dev modal deploy --env=dev -m jobs.session_analysis.main   # Dev
ENV=prod modal deploy --env=main -m jobs.session_analysis.main  # Prod
```

## API Authentication

All endpoints require Bearer token authentication:
```bash
curl -X POST "https://gigaml--jobs-fastapi-app.modal.run/backfill_session_analysis" \
  -H "Authorization: Bearer $JOBS_API_TOKEN"
```

Get your token from the vault/secrets management system.

## Support

For issues or questions:
1. Check the Troubleshooting section in BACKFILL_OPERATIONS.md
2. Review Modal logs: https://modal.com/apps/gigaml/session-analysis
3. Check relevant service logs in the codebase
