# Chat Pump

## Overview
The chat pump is responsible for draining inbound WhatsApp/SMS conversations from Redis and handing them off to Modal functions that drive the per-org LLM processing pipeline. Ingress enqueues messages (per-org sessions) into Redis, and the chat pump ensures each organization has a dedicated worker that takes ownership of a session, calls the LLM, and sends the Twilio response.

## Architecture

### Module Structure
```
chat_pump/
├── modal_coordinator.py   # Modal app definitions (process_queue_for_org, watchdog, etc.)
├── spawn_service.py       # Message handling & pump spawning (handle_message, spawn_pump_for_org)
├── pump.py                # Per-org pump logic (ChatPump class)
├── watchdog_service.py    # Watchdog crash recovery logic
├── liveness_service.py    # Pump liveness check logic
├── heartbeat_service.py   # Unified HeartbeatService for lock TTL refresh
├── constants.py           # Configuration constants (timeouts, intervals)
└── README.md
```

### Components
- **Spawn Service** (`spawn_service.py`): Entry point for message ingestion. `handle_message()` performs idempotency check, creates payload, enqueues to Redis, and spawns pump. `spawn_pump_for_org()` handles local vs Modal spawning.
- **Watchdog** (long-running): A 24-hour Modal function that continuously monitors for crashed pumps. Acquires a singleton lock with heartbeat to prevent duplicates. Scans the org registry every 30 seconds, checks for orphaned sessions (in processing but no lock), requeues them, and spawns pumps. Abandons sessions after 3 failed recovery attempts.
- **Watchdog Keeper** (scheduled): Runs every 2 minutes to check if the watchdog is alive by verifying its lock exists. If the lock is missing (watchdog crashed), spawns a new watchdog instance.
- **Pump Liveness Check** (scheduled): Runs every 5 minutes as a safety net. Uses the org registry to find orgs with queued work and spawns pumps if needed. Catches the edge case where enqueue succeeded but pump spawn failed.
- **Per-Org Pump** (`pump.py`): Each Modal pump instance (spawned via `modal_coordinator.process_queue_for_org`) polls its org's `active_convs` for work. Claiming a session atomically registers it in the processing set, acquires a lease-lock with heartbeat, drains the per-session queue, calls the LLM, marks messages sent, sends the Twilio response, and cleans up.
- **Heartbeat Service** (`heartbeat_service.py`): Unified service for refreshing lock TTLs. Used by both session locks (pump) and watchdog lock. Configured via constructor with lock key, TTL, and interval.
- **Queue Store**: `ChatQueueStore` wraps Redis for durable storage. Stores payloads, per-session queues, active session lists, processing sets, locks, retry counters, and the global org registry.

### Org Registry
Both the watchdog and pump liveness service use a global **org registry** (`orgs:registry` SET) to discover orgs with work, avoiding expensive Redis SCAN operations across cluster shards.

**Lifecycle:**
1. **Registration**: At ingress, `check_and_enqueue_message()` adds the org_id to the registry and writes org-specific keys
2. **Discovery**: Watchdog and liveness services iterate over registered orgs
3. **Cleanup**: `unregister_org_if_empty()` removes an org when BOTH `active_convs` queue AND `processing` set are empty

This ensures interval processes can find orgs with either queued or in-flight work.

### Flow Diagram
```
Incoming webhook (Twilio)
         ↓
  spawn_service.handle_message()
  - Idempotency check (skip if duplicate)
  - Create MessagePayload
  - Enqueue to Redis + Org Registry
  - spawn_pump_for_org()
         ↓
  ┌──────────────────────────────────────┐
  │                                      │
Watchdog (long-running)        Liveness Check (5min)
- Checks org registry          - Checks org registry
- Detects crashed pumps        - Spawns pumps for
- Requeues orphaned sessions     orgs with queued work
- Spawns pumps                       
  │                                      │
  └──────────────────────────────────────┘
         ↓
Per-org pump (Modal function)
         ↓
Session processing (via TaskGroup):
1. Acquire lock
2. Start TaskGroup: HeartbeatService.run() + _process_messages()
3. Fetch pending messages
4. Call LLM
5. Send Twilio response (heartbeat auto-cancels if lock lost)
6. Mark messages replied
7. Cleanup session
         ↓
cleanup_session() → unregister if empty
```

### Redis Data Structures
- `orgs:registry` (SET): Global registry of orgs with potential work. Populated at ingress, cleaned up after session processing.
- `active_convs:{org_id}` (LIST): Session keys with pending messages. Pumps poll this list to find work.
- `processing:{org_id}` (SET): Session keys currently being processed. Used for crash recovery.
- `queue:{org_id}:{session_key}` (ZSET): Per-session message queue ordered by timestamp.
- `job:{org_id}:{msg_id}` (STRING): Message payload JSON.
- `lock:{org_id}:{session_key}` (STRING): Session lock with lease token. TTL refreshed by heartbeat.
- `watchdog:lock` (STRING): Singleton watchdog lock with lease token.
- `retry:{org_id}:{session_key}` (STRING): Retry count for watchdog recovery.
- `enqueued:{org_id}:{msg_id}` (STRING): Idempotency marker to prevent duplicate enqueues.
- `sent:{org_id}:{msg_id}` (STRING): Idempotency marker to prevent duplicate sends.

### Lock & Heartbeat Pattern
Both session locks and the watchdog lock now use the unified `HeartbeatService`, leveraging `await asyncio.wait(...)` to run the heartbeat and processing concurrently.

1. **Acquire**: `SET lock_key lease_token EX ttl NX` - returns token if acquired
2. **TaskGroup**: Run `HeartbeatService.run()` and main work concurrently
3. **Heartbeat**: Refreshes TTL at configured interval (Lua script ensures ownership)
4. **Lock Lost**: If refresh fails, `HeartbeatService.run()` raises `LockLostError`
5. **Auto-Cancel**: `TaskGroup` automatically cancels the main work task
6. **Cleanup**: If lock lost, skip release (don't own it). Otherwise, release normally.

This pattern ensures immediate cancellation of expensive operations (LLM calls, scans) when lock is lost.

| Lock Type | TTL | Heartbeat Interval | Checker |
|-----------|-----|-------------------|---------|
| Session | 60s | 15s | Watchdog |
| Watchdog | 120s | 30s | Keeper |

## Deployment

### Local Development
```bash
ENV=dev ./agents/deploy_chat_pump.sh
```
This deploys the Modal app against the `dev` environment. Ensure `modal` CLI is in PATH and `PYTHONPATH` includes the repo root before running.

### CI/CD
GitHub Actions runs `.github/workflows/deploy-chat-pump.yml` on pushes to `dev` or `main` and exposes a manual `workflow_dispatch`. The workflow checks out the repo, installs Python 3.12, installs Modal, and executes `ENV=dev|prod ./agents/deploy_chat_pump.sh` depending on the target branch.

### Environments
- **dev**: Target this when testing changes locally or verifying a new pump behavior before wider rollout.
- **prod**: Use for production deployments once the dev workflow and health checks (pump liveness, Twilio throughput) are validated.

## Configuration

### Required Secrets
- `MODAL_TOKEN_ID`: Modal authentication identifier used for CLI deploy commands.
- `MODAL_TOKEN_SECRET`: Pairing secret for the Modal token (sets the `modal` CLI session).
- `VAULT_TOKEN` (if the pump reads secrets via `vault.py` locally): Provides access to Twilio auth secrets.

### Environment Variables
- `ENV`: Set to `dev`, `prod`, or `local` to control which Modal environment the deployment targets. When `ENV=local`, `spawn_service` uses `asyncio.create_task()` instead of Modal.
- `PYTHONPATH`: Should include the repo root when running scripts so Modal can import `agents/`.

### Constants (`constants.py`)
```python
# Pump configuration
POLL_TIMEOUT = 5          # seconds to poll for work
MAX_RUNTIME = 540         # 9 minutes max runtime
LLM_TIMEOUT = 90          # max seconds for LLM call
MAX_LLM_ATTEMPTS = 3      # retry attempts for LLM
MAX_BACKOFF_SECONDS = 2
BASE_BACKOFF_SECONDS = 0.5

# Heartbeat configuration
SESSION_HEARTBEAT_INTERVAL = 15   # seconds between session lock refreshes
WATCHDOG_HEARTBEAT_INTERVAL = 30  # seconds between watchdog lock refreshes
```

## Monitoring

### View Logs
```bash
modal app logs chat-pump --env=dev
```

### Check Status
```bash
modal app list --env=dev
```

### Key Metrics to Watch
- Watchdog stats: `recovered`, `abandoned`, `orgs_scanned`, `pumps_spawned`
- Liveness stats: `orgs_checked`, `orgs_with_work`, `orgs_cleaned`, `pumps_spawned`
- Watchdog keeper: "healthy" vs "spawned" status
- Spawn service: `HandleResult.SUCCESS`, `DUPLICATE`, `ENQUEUE_FAILED`

## Development Workflow
1. Make code changes in `agents/chat_pump/` or `agents/communication_manager/`.
2. Run unit tests under `agents/tests/chat_pump/` (e.g., `pytest agents/tests/chat_pump`).
3. Deploy to `dev` via `ENV=dev ./agents/deploy_chat_pump.sh` or trigger the GitHub workflow.
4. Verify watchdog/pump behavior via logs & pump liveness command.
5. Once stable, merge to `main` and let the workflow deploy to prod.

## Troubleshooting

### Common Issues
- **Watchdog keeps requeuing the same session**: Check `retry:{org_id}:{session_key}` counter. After 3 retries, the session is abandoned. Investigate why the pump keeps crashing (LLM timeout? Twilio error?).
- **Modal pump fails to spawn from FastAPI**: The spawn_service retries once and logs failures. Verify `MODAL_TOKEN_ID/SECRET` and that the Modal app `chat-pump` is deployed. Liveness check will eventually spawn the pump.
- **Org stuck in registry**: If an org has no work but remains in registry, check if `processing:{org_id}` has orphaned sessions. Watchdog should clean these up.
- **Watchdog not running**: Check watchdog keeper logs. If keeper repeatedly spawns watchdog, the watchdog may be crashing immediately (check watchdog logs for errors).
- **Duplicate messages**: `handle_message()` returns `HandleResult.DUPLICATE` if the message was already enqueued. Check `enqueued:{org_id}:{msg_id}` key in Redis.
