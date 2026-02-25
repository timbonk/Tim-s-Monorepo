# Session Analysis Backfill Operations Guide

This guide covers two complementary backfill operations for the session-analysis Modal app:
1. **Session Analysis Backfill** - Run/re-run session analysis on conversations missing this field
2. **Post Conversation Code (PCC) Backfill** - Re-execute post conversation code for historical conversations

Both operations use the same efficient scroll API for handling large result sets and support flexible date ranges, org-specific filtering, and detailed reporting.

---

## Quick Reference

| Operation | Endpoint | Use Case | Key Features |
|-----------|----------|----------|--------------|
| **Session Analysis** | `POST /backfill_session_analysis` | Backfill missing session analysis field | Date range, org filtering, max_docs limit |
| **Post Conv. Code** | `POST /backfill_pcc` | Re-execute PCC on historical conversations | Agent filtering, only_failed filter, dry-run |

---

## Session Analysis Backfill

### Overview

Runs session analysis on conversations that are missing the `session_analysis` field in Elasticsearch. This is useful when:
- Session analysis service was down for extended periods (e.g., 10+ hours)
- You need to re-analyze conversations with updated logic
- Backfilling a new organization with historical conversations

### How to Use

#### Step 1: Determine Your Parameters

```
- start_date: Timestamp in milliseconds (defaults to 1 hour ago)
- end_date: Timestamp in milliseconds (defaults to now)
- org_id: (optional) Organization UUID - if omitted, queries all orgs
- max_docs: (optional) Max documents to process, default 1000, max 30,000
```

#### Step 2: Test with Dry Run (Optional)

While there's no explicit dry_run parameter for session analysis, you can test with small `max_docs`:

```bash
curl -X POST "https://gigaml-dev--jobs-fastapi-app.modal.run/backfill_session_analysis" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_JOBS_API_TOKEN" \
  -d '{
    "start_date": '$(date -u -d '1 hour ago' +%s000)',
    "end_date": '$(date -u +%s000)',
    "max_docs": 10
  }'
```

#### Step 3: Execute the Backfill

```bash
curl -X POST "https://gigaml--jobs-fastapi-app.modal.run/backfill_session_analysis" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_JOBS_API_TOKEN" \
  -d '{
    "start_date": '$(date -u -d '10 hours ago' +%s000)',
    "end_date": '$(date -u +%s000)',
    "max_docs": 15000
  }'
```

**Production URL**: `https://gigaml--jobs-fastapi-app.modal.run/backfill_session_analysis`

#### Step 4: Monitor Execution

```json
Response:
{
  "job_id": "call-abc123xyz"
}
```

Monitor in Modal dashboard:
- **Production**: https://modal.com/apps/gigaml/session-analysis
- **Dev**: https://modal.com/apps/gigaml-dev/session-analysis

### Request Parameters

#### Optional Parameters
- `start_date` (int) - Start timestamp in milliseconds. Defaults to 1 hour ago if omitted
- `end_date` (int) - End timestamp in milliseconds. Defaults to current time if omitted
- `org_id` (string) - Organization ID. If provided, queries `calls_{org_id}_read`, else `calls_*_read`
- `max_docs` (int) - Maximum documents to process. Default: 1000, Max: 30,000
- `index` (string) - Override Elasticsearch index pattern (rarely needed)

### Response Model

```json
{
  "status": "success",
  "summary": {
    "total_conversations_found": 15000,
    "total_processed": 14987,
    "total_failed": 13,
    "success_rate": 0.9991
  },
  "failed_conversations": [
    {
      "conversation_id": "conv-123",
      "org_id": "org-456",
      "index": "calls_org-456_read",
      "status": "failed",
      "error": "Error message"
    }
  ],
  "execution_time_ms": 45230.5,
  "index_used": "calls_*_read"
}
```

### Common Scenarios

#### Scenario 1: Backfill Last 10 Hours (Service Outage Recovery)
```bash
curl -X POST "https://gigaml--jobs-fastapi-app.modal.run/backfill_session_analysis" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_JOBS_API_TOKEN" \
  -d '{
    "start_date": '$(date -u -d '10 hours ago' +%s000)',
    "end_date": '$(date -u +%s000)',
    "max_docs": 15000
  }'
```

#### Scenario 2: Backfill Specific Organization
```bash
ORG_ID="550e8400-e29b-41d4-a716-446655440000"
curl -X POST "https://gigaml--jobs-fastapi-app.modal.run/backfill_session_analysis" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_JOBS_API_TOKEN" \
  -d "{
    \"org_id\": \"$ORG_ID\",
    \"start_date\": 1700000000000,
    \"end_date\": 1700500000000,
    \"max_docs\": 5000
  }"
```

#### Scenario 3: Backfill Date Range
```bash
# Convert dates to milliseconds
# Start: Nov 1, 2024 00:00:00 UTC = 1730419200000
# End:   Nov 6, 2024 00:00:00 UTC = 1731024000000

curl -X POST "https://gigaml--jobs-fastapi-app.modal.run/backfill_session_analysis" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_JOBS_API_TOKEN" \
  -d '{
    "start_date": 1730419200000,
    "end_date": 1731024000000,
    "max_docs": 20000
  }'
```

#### Scenario 4: Use Defaults (Last 1 Hour, All Orgs)
```bash
curl -X POST "https://gigaml--jobs-fastapi-app.modal.run/backfill_session_analysis" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_JOBS_API_TOKEN" \
  -d '{}'
```

### Performance Notes

- Uses Elasticsearch scroll API with 5000 batch size for efficient querying
- Processes conversations in batches of 10 with concurrent execution
- Typical performance: ~1000 conversations per minute on standard config
- For 15,000 conversations: ~15 minutes execution time
- For larger backfills (>30,000), split into multiple date ranges

### Best Practices

1. **Start small**: Begin with `max_docs: 100` to verify your parameters
2. **Test org filtering**: If targeting specific org, verify the org_id is correct
3. **Monitor logs**: Check Modal dashboard logs for any processing errors
4. **Check failure rate**: Review failed_conversations in response
5. **Space out large jobs**: Don't run multiple large backfills simultaneously
6. **Use reasonable time ranges**: Smaller date ranges complete faster (good for testing)

---

## Post Conversation Code (PCC) Backfill

### Overview

Re-executes post conversation code (PCC) for historical conversations. PCC is custom code that runs after a conversation ends, typically for integrations (e.g., updating external systems, logging analytics).

Use cases:
1. **Fix Failed PCCs** - Re-run PCC for conversations where it previously failed
2. **Apply Updated PCC** - Execute new/updated PCC logic on historical conversations
3. **Backfill Missing Data** - Run PCC on conversations that didn't have it originally

### How to Use

#### Step 1: Identify Conversations to Backfill

Determine:
- **Organization ID** (`org_id`) - Required
- **Medium**: `"voice"` or `"chat"` - Required
- **Date range** (`start_date`, `end_date` in milliseconds) - Required
- **Filter criteria**:
  - `agent_id` - Specific agent
  - `agent_template_id` - Specific agent template version
  - `only_failed: true` - Only conversations where PCC previously failed

#### Step 2: Prepare the PCC

Either:
- **Option A**: Provide `post_conversation_code` directly in the request
- **Option B**: Provide `agent_id` and the job will fetch PCC from agent configuration

#### Step 3: Test with Dry Run

Always start with a dry run to verify your query:

```bash
curl -X POST "https://gigaml-dev--jobs-fastapi-app.modal.run/backfill_pcc" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_JOBS_API_TOKEN" \
  -d '{
    "org_id": "your-org-id",
    "medium": "voice",
    "start_date": 1730000000000,
    "end_date": 1730100000000,
    "agent_id": "your-agent-id",
    "only_failed": true,
    "dry_run": true,
    "max_conversations": 100
  }'
```

This returns how many conversations match your criteria without executing anything.

#### Step 4: Execute the Backfill

Once verified, run with `dry_run: false`:

```bash
curl -X POST "https://gigaml--jobs-fastapi-app.modal.run/backfill_pcc" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_JOBS_API_TOKEN" \
  -d '{
    "org_id": "your-org-id",
    "medium": "voice",
    "start_date": 1730000000000,
    "end_date": 1730100000000,
    "agent_id": "your-agent-id",
    "only_failed": true,
    "dry_run": false,
    "rate_limit": 10,
    "max_conversations": 30000,
    "update_elastic": true
  }'
```

**Production URL**: `https://gigaml--jobs-fastapi-app.modal.run/backfill_pcc`

#### Step 5: Monitor Execution

The response contains a `job_id`:
```json
{
  "job_id": "call-abc123xyz"
}
```

Monitor in Modal dashboard:
- **Production**: https://modal.com/apps/gigaml/session-analysis
- **Dev**: https://modal.com/apps/gigaml-dev/session-analysis

### Request Parameters

#### Required
- `org_id` (string) - Organization ID (used to construct index)
- `medium` (string) - `"voice"` or `"chat"`
- `start_date` (int) - Start timestamp in milliseconds
- `end_date` (int) - End timestamp in milliseconds

#### PCC Source (choose one)
- `post_conversation_code` (string) - Provide PCC directly
- `agent_id` (string) - Fetch PCC from agent configuration

#### Optional Filters
- `agent_template_id` (string) - Filter by specific agent template version
- `only_failed` (boolean) - Default `true`. Only process conversations where PCC previously failed in `api_metrics`

#### Execution Options
- `dry_run` (boolean) - Default `false`. Preview without executing
- `rate_limit` (int) - Default `10`. Concurrent executions (1-50)
- `max_conversations` (int) - Default `30000`. Maximum conversations to process (1-100000)
- `update_elastic` (boolean) - Default `false`. Update ES documents with execution results

### Response Model

```json
{
  "status": "success",
  "summary": {
    "total_conversations_found": 500,
    "total_processed": 500,
    "total_failed": 2,
    "success_rate": 0.996
  },
  "results": [
    {
      "conversation_id": "conv-123",
      "success": true,
      "duration_ms": 245.3,
      "error": null,
      "logs": [...]
    }
  ],
  "failed_conversation_ids": ["conv-456", "conv-789"],
  "execution_time_ms": 125430.0,
  "index_used": "calls_org-id_read"
}
```

### Variables Available in PCC

When your PCC executes, these variables are available:

```python
# Conversation data
call_data          # Full ES document with all conversation fields
events            # Empty list (mocked for historical backfill)

# Session analysis data (extracted for convenience)
analysis          # Full session_analysis object (summary, sentiment, etc.)
resolution_result # {"resolution_status": "...", "resolution_reasoning": [...]}
tags             # List of tag strings
custom_fields    # List of custom field objects
```

### Example PCC Code

```python
# Access conversation ID
conversation_id = call_data.get("call_id")
external_id = call_data.get("external_conversation_id")

# Use session analysis
if resolution_result:
    status = resolution_result.get("resolution_status")
    if status == "resolved":
        logger.info(f"Conversation {conversation_id} was resolved")

# Check tags
if "refund" in tags:
    logger.info("Refund conversation detected")

# Make API calls (e.g., to external system)
import requests
response = requests.post(
    "https://api.example.com/webhook",
    json={
        "conversation_id": external_id,
        "summary": analysis.get("summary"),
        "tags": tags
    }
)
```

### Common Scenarios

#### Scenario 1: Fix Failed DoorDash Integration
```json
{
  "org_id": "doordash-org-id",
  "medium": "voice",
  "start_date": 1730000000000,
  "end_date": 1730500000000,
  "agent_id": "doordash-agent-id",
  "only_failed": true,
  "dry_run": false,
  "rate_limit": 10,
  "update_elastic": true
}
```

#### Scenario 2: Apply Updated PCC to All Recent Conversations
```json
{
  "org_id": "your-org-id",
  "medium": "chat",
  "start_date": 1730500000000,
  "end_date": 1731000000000,
  "post_conversation_code": "# Your updated PCC here\nlogger.info('Running updated PCC')\n# ... rest of code",
  "only_failed": false,
  "dry_run": false,
  "rate_limit": 20,
  "max_conversations": 10000
}
```

#### Scenario 3: Backfill Specific Agent Template
```json
{
  "org_id": "your-org-id",
  "medium": "voice",
  "start_date": 1730000000000,
  "end_date": 1730500000000,
  "agent_template_id": "template-v2-id",
  "agent_id": "agent-id",
  "only_failed": true,
  "dry_run": false
}
```

### Performance Notes

- Uses Elasticsearch scroll API with 5000 batch size for efficient querying
- Concurrent execution with configurable rate limiting
- Default max: 30,000 conversations per job (configurable up to 100,000)
- For larger backfills, split into multiple date ranges or time slices
- Rate limit recommendations:
  - Simple PCC (logging only): 20-50 concurrent
  - PCC with API calls: 5-15 concurrent
  - PCC with heavy computation: 3-10 concurrent

### Best Practices

1. **Always start with dry_run: true** to verify your query
2. **Test with max_conversations: 1-10** before running on thousands
3. **Use rate_limit** appropriately based on PCC complexity
4. **Set update_elastic: true** if you want to track backfill execution in ES
5. **Monitor the Modal dashboard** during execution for errors
6. **Check logs** to verify PCC executed correctly on sample conversations
7. **Start with only_failed: false** first to validate your PCC, then only_failed: true for actual fix

---

## General Guidelines

### Timestamp Conversion

Convert human-readable dates to milliseconds:

```bash
# Mac/Linux
date -d "2024-11-06" +%s000

# Python
from datetime import datetime
timestamp_ms = int(datetime(2024, 11, 6).timestamp() * 1000)
# Result: 1730851200000

# JavaScript
new Date("2024-11-06").getTime()
```

### API Token Management

Store your token securely:
```bash
export JOBS_API_TOKEN="your-token-here"

# Then use in requests
curl -X POST "https://..." \
  -H "Authorization: Bearer $JOBS_API_TOKEN" \
  ...
```

### Monitoring Progress

1. **Get job ID from response**
   ```bash
   JOB_ID="call-abc123xyz"
   ```

2. **Check job status**
   ```bash
   curl "https://gigaml--jobs-fastapi-app.modal.run/job/$JOB_ID" \
     -H "Authorization: Bearer $JOBS_API_TOKEN"
   ```

3. **Monitor in Modal dashboard**
   - Dev: https://modal.com/apps/gigaml-dev/session-analysis
   - Prod: https://modal.com/apps/gigaml/session-analysis

4. **Cancel if needed**
   ```bash
   curl -X POST "https://gigaml--jobs-fastapi-app.modal.run/jobs/cancel/$JOB_ID" \
     -H "Authorization: Bearer $JOBS_API_TOKEN"
   ```

---

## Deployment

Both backfill functions are part of the session-analysis app. To deploy:

```bash
cd /Users/khang/services/jobs
export PYTHONPATH="${PYTHONPATH:-}:$(pwd)/.."

# Dev deployment
ENV=dev modal deploy --env=dev -m jobs.session_analysis.main

# Production deployment
ENV=prod modal deploy --env=main -m jobs.session_analysis.main
```

**Note**: You only need to deploy `jobs.session_analysis.main` (not a separate app for each backfill).

---

## Troubleshooting

### 404 Not Found
**Problem**: Endpoint returns 404
**Solution**: Ensure both `jobs.main` and `jobs.session_analysis.main` are deployed

### Timeout
**Problem**: Job times out
**Solution**:
- Reduce `max_conversations` for session analysis
- Reduce `rate_limit` for PCC (may be overloaded)
- Split large jobs into smaller date ranges

### No Conversations Found
**Problem**: `total_conversations_found: 0`
**Solution**:
- Verify date range and timestamp format (milliseconds)
- Check org_id is correct
- For PCC: verify `only_failed` filter and agent filters
- Use smaller date range for testing

### PCC Errors
**Problem**: High failure rate or specific execution errors
**Solution**:
- Check Modal logs for detailed error messages
- Test PCC with `max_conversations: 1` first
- Verify PCC has access to required variables
- For session analysis: check if conversations have required fields

### Elasticsearch Connection Issues
**Problem**: ES errors in logs
**Solution**:
- Verify ES cluster is healthy
- Check network connectivity
- Reduce batch sizes if ES is overloaded
- Retry after waiting a few minutes

---

## Related Documentation

- [Session Analysis Service](../session_analysis/)
- [Modal Deployment Guide](../DEPLOYMENT.md)
- [Elasticsearch Index Mappings](../elastic/)
