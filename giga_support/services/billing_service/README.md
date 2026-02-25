Billing Service — Query Spec (v0)

Scope
- Defines the minimal, safe query model for billing usage per SKU.
- Source of truth for JSON schema → `types.py` (`SKUQuerySpec`, `AggregatorSpec`).
- Compilation/execution → `compiler.py`, `executor.py`.
 - Minimums and billing fields → `service.py` computes and exposes commitment info.

SKU Storage
- Table: `analytics.BillingSKU` (one row per org+sku).
- Fields used here: `query_key` (hardened) + `query_spec` (safe JSON).

SKUQuerySpec (JSON)
- `medium` (chat|voice|email): which index to read; resolved via `elastic_client.get_read_index_by_ticket_medium(org_id, medium)`.
- `time_field` (str): field for the billing month range.
- `must` (list[clause]): ES bool.must clauses (e.g., `{ "term": { "environment": "prod" } }`). Keep simple terms/ranges only.
- `aggregator` (object): how to compute the result
  - `type`: `count | sum_script | value_count | sum`
  - `script` (sum_script only): painless source
  - `field` (value_count/sum): field name
- `requires_team_scope` (bool): if true and `team_id` is provided, inject `terms { agent_id: [...] }`.
- `nested_path` (str?, optional): set only when aggregating inside a nested field.

Compilation Rules (compiler.py)
- Cycle → `[start_ms, end_ms)` computed from `{year, month}` in UTC.
- Non‑nested: top‑level `bool.must` includes `{ range: { time_field: { gte, lt } } }`.
- Nested: time range is applied inside the nested filter; top‑level keeps global filters (e.g., environment).
- Team scope: resolve team→agent_ids; if empty list, inject `term { agent_id: "__no_match__" }` to yield 0.
- All requests: `size: 0`, `track_total_hits: true`. Aggregations attached under `aggs.result` when needed.

Result Extraction (executor.py)
- COUNT → `hits.total.value`
- SUM_SCRIPT → `aggregations.result.value`
- VALUE_COUNT (nested) → `aggregations.result.filtered.count.value`
- SUM → non‑nested: `aggregations.result.value`; nested: `aggregations.result.filtered.sum.value`

Supported Query Keys (v0)
- `voice_calls_count` (COUNT on VOICE):
  - must: `term environment=prod`
  - time_field: `created_at`
- `voice_minutes_ceil_sum` (SUM_SCRIPT on VOICE):
  - script: `Math.ceil((doc.containsKey('duration_seconds') && !doc['duration_seconds'].empty ? doc['duration_seconds'].value : 0) / 60.0)`
  - must: `term environment=prod`, time_field: `created_at`
- `sms_sent_count` (nested VALUE_COUNT on VOICE.tool_logs_v2):
  - nested_path: `tool_logs_v2`, time_field: `tool_logs_v2.timestamp`
  - must (nested): `term tool_logs_v2.name=send_sms`, `term tool_logs_v2.success=true`; plus top‑level `term environment=prod`

Minimal JSON Examples
1) Calls (COUNT)
```json
{
  "medium": "voice",
  "time_field": "created_at",
  "must": [{"term": {"environment": "prod"}}],
  "aggregator": {"type": "count"},
  "requires_team_scope": true
}
```

2) Billed minutes (SUM_SCRIPT)
```json
{
  "medium": "voice",
  "time_field": "created_at",
  "must": [{"term": {"environment": "prod"}}],
  "aggregator": {"type": "sum_script", "script": "Math.ceil((doc.containsKey('duration_seconds') && !doc['duration_seconds'].empty ? doc['duration_seconds'].value : 0) / 60.0)"},
  "requires_team_scope": true
}
```

3) SMS sent (nested VALUE_COUNT)
```json
{
  "medium": "voice",
  "time_field": "tool_logs_v2.timestamp",
  "nested_path": "tool_logs_v2",
  "must": [
    {"term": {"tool_logs_v2.name": "send_sms"}},
    {"term": {"tool_logs_v2.success": true}},
    {"term": {"environment": "prod"}}
  ],
  "aggregator": {"type": "value_count", "field": "tool_logs_v2.name"},
  "requires_team_scope": true
}
```

Adding/Updating a SKU
- Insert/update `BillingSKU` with `sku_code`, `name`, `ticket_medium`, `unit_name`, optional `price_usd_per_unit`, `query_key`, and `query_spec` as above.
- Keep `must` minimal and explicit; always include `environment=prod`.

Per‑SKU Minimum Spend (simple)
- Optional `analytics.BillingSKU.min_monthly_commitment_usd` enforces a minimum charge per SKU.
- Server computes for each priced item:
  - `usage_cost_usd` = `sku_count * unit_price_usd`
  - `cost_usd` = `max(usage_cost_usd, min_monthly_commitment_usd or 0)`
  - `min_monthly_commitment_usd` (echoed back) and `commitment_applied` (boolean)
  These fields allow the UI to explain when a minimum commitment determines the bill.
