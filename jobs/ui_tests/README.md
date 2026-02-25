# UI Tests

Browser-based UI testing using Stagehand and Browserbase with Supabase persistence.
```

## API Usage

```bash
# Run tests (client provides test definitions)
curl -X POST http://localhost:8081/ui_tests/run \
  -H "Authorization: Bearer $JOBS_API_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "tests": [
      {
        "name": "tickets_test",
        "instructions": "Go to tickets table and extract ticket details"
      }
    ]
  }'
```

## Deployment
```bash
ENV=dev PYTHONPATH="$(pwd)/..:${PYTHONPATH:-}" modal deploy --env dev -m jobs.ui_tests.main
```
