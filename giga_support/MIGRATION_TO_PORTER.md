# Giga Support: Azure App Service → Porter (EKS) Migration

## Compute Resources to Replicate

| | Dev (`dev-support-gigaml`) | Prod (`support-gigaml`) |
|---|---|---|
| vCPUs / RAM per instance | 2 vCPU / 8 GB | 8 vCPU / 32 GB |
| Instances | 1 | 10 |
| Startup command | `gunicorn giga_support.wsgi --threads 4` | same |
| Python | 3.12 | 3.12 |
| Health check | `/health` | `/health` |
| Custom domain | `backend.gigaml.net` | `backend.gigaml.com` |

## Required Porter Env Vars (6 total)

All other secrets (Twilio, Slack, Elastic, LiveKit, etc.) are fetched at runtime from **AWS Secrets Manager** via `get_secret()` in `shared/utils/vault.py`. They do not need to be set as env vars.

| Env Var | Purpose | Value |
|---|---|---|
| `ENV` | Settings selection, behavior branching | `dev` or `prod` |
| `WEBSITE_HOSTNAME` | Triggers `production.py`, sets `ALLOWED_HOSTS` + `CSRF_TRUSTED_ORIGINS` | `backend.gigaml.com` (prod) / `backend.gigaml.net` (dev) |
| `AZURE_POSTGRESQL_CONNECTIONSTRING` | DB connection string parsed in `production.py` | Get from Azure: `az webapp config appsettings list --name {app} --resource-group support-gigaml_group --query "[?name=='AZURE_POSTGRESQL_CONNECTIONSTRING'].value" -o tsv` |
| `AWS_ACCESS_KEY_ID` | Powers boto3 → AWS Secrets Manager for all `get_secret()` calls | Get from Azure: same command, swap name |
| `AWS_SECRET_ACCESS_KEY` | Powers boto3 | Get from Azure: same command, swap name |
| `AWS_DEFAULT_REGION` | boto3 default region | `us-east-1` |

> **Note on `WEBSITE_HOSTNAME`**: This is an Azure-injected var. `manage.py` and `wsgi.py` check `if 'WEBSITE_HOSTNAME' in os.environ` to load production settings. On Porter, just set it to the domain. Long-term, refactor to use `ENV` instead.

## Azure Env Vars That Are NOT Needed

| Env Var | Reason |
|---|---|
| `ADMIN_API_KEY`, `CHAT_SERVICE_TOKEN`, `CHAT_SERVICE_URL`, `CLIENT_ID`, `CLIENT_SECRET`, `ES_INDEX_PREFIX`, `PROJECT_ID` | Not referenced in giga_support code |
| `AUTH_API_KEY`, `AUTH_URL`, `ELASTIC_API_KEY`, `ELASTIC_ENDPOINT` | Fetched via `get_secret()` from AWS Secrets Manager |
| `REDIS_*` (all 5 vars) | Redis is unused — `CHANNEL_LAYERS` is configured but nothing calls `channel_layer`/`group_send`. Prod runs WSGI so ASGI/Channels never loads |
| `OTEL_PYTHON_INSTRUMENTATION_ELASTICSEARCH_CAPTURE_SEARCH_QUERY` | Optional OpenTelemetry config |
| `SCM_DO_BUILD_DURING_DEPLOYMENT`, `WEBSITE_HEALTHCHECK_MAXPINGFAILURES`, `WEBSITE_HTTPLOGGING_RETENTION_DAYS` | Azure platform-only settings |

## Managed Identity: Safe to Ignore

Prod has a SystemAssigned managed identity with **Owner** on `support-gigaml_group`, but:
- PostgreSQL uses password auth, not managed identity (`activeDirectoryAuth: Disabled`)
- No Azure Identity SDK imports (`DefaultAzureCredential`, `ManagedIdentityCredential`) in the codebase
- All secrets come from AWS Secrets Manager via boto3 + explicit AWS keys

The identity is unused by application code.
