Billing Dashboard — Query Types & Usage

- Purpose: Frontend docs for the Billing page and the backend query model it consumes.
- Scope: v0 cards (Calls, Billed Minutes, SMS) plus priced usage table.

Data Flow

- UI: `page.tsx` renders cycle/team selectors → calls `useBillingMetrics.loadMetrics`.
- API call: `POST /analytics/billing/get_metrics` with `{ billing_cycle: { year, month }, team_id? }`.
- Response: `BillingMetricsResponse` with `cards`, `priced_items[]`, `totals`.

Types (frontend)

- `BillingCycle { year: number; month: number }` (`workflows/frontend/types/billing.ts:1`).
- `BillingMetricsResponse { cards, priced_items[], totals }` (`workflows/frontend/types/billing.ts:31`).

Quick Example

```ts
const { loadMetrics, metrics } = useBillingMetrics();
// October 2025, org-wide
await loadMetrics({ year: 2025, month: 10 });
// Team-scoped
await loadMetrics({ year: 2025, month: 10 }, '<team_id>');
```

Request/Response (wire format)

```jsonc
POST /analytics/billing/get_metrics
{
  "billing_cycle": { "year": 2025, "month": 10 },
  "team_id": "optional"
}

// 200 OK
{
  "cards": {
    "calls_total": 1234,
    "billed_minutes_total": 3456,
    "sms_sent_total": 789
  },
  "priced_items": [
    {"sku_code":"voice_minute","name":"Voice minutes","unit_name":"minutes","unit_price_usd":"0.0025","sku_count":3456,"cost_usd":"8.64"}
  ],
  "totals": { "total_cost_usd": "8.64", "currency": "USD" }
}
```

Backend Model (what the UI is visualizing)

- Django model `analytics.BillingSKU` defines billable items per org.
- Each SKU holds a hardened `query_key` and a safe `query_spec` used to compile an Elasticsearch query.
- Response “cards” are simple counts; the table renders only SKUs that have a non-null `price_usd_per_unit`.

Query Spec Schema (safe, minimal)

- Stored as JSON; validated by `services/billing_service/types.py` → `SKUQuerySpec`.
- Fields:
  - `medium`: `chat | voice | email` (which index to query)
  - `time_field`: field for time range (e.g., `created_at`, or nested `tool_logs_v2.timestamp`)
  - `must`: array of term/range clauses to always apply (e.g., `{ term: { environment: "prod" } }`)
  - `aggregator`: how to compute the result
    - `type`: one of `count | sum_script | value_count | sum`
    - `script` (for `sum_script`) or `field` (for `value_count`/`sum`)
  - `requires_team_scope`: boolean (if true and team_id is provided, inject `terms agent_id: [...]`)
  - `nested_path`: optional when aggregating inside a nested field (e.g., `tool_logs_v2`)

Query Keys (v0)

- voice_calls_count → total calls (COUNT)
- voice_minutes_ceil_sum → billed minutes (per-call ceil) via SUM_SCRIPT
- sms_sent_count → successful outbound SMS via nested VALUE_COUNT

Compilation Rules (high level)

- Cycle → `[start_ms, end_ms)` computed in UTC from `{year, month}`.
- Team scope: when `team_id` is present and SKU requires scoping, inject `terms { agent_id: [team agents] }`.
  - If a team resolves to 0 agents, compiler injects `term { agent_id: "__no_match__" }` to return 0.
- Non-nested queries: top-level `bool.must` includes the time `range` on `time_field`.
- Nested queries: time `range` moves inside the nested aggregation’s filter; top-level keeps global (e.g., environment) filters only.

Concrete Examples (compiled bodies)

1. Calls — COUNT (index=voice tickets read alias)

```jsonc
{
  "size": 0,
  "track_total_hits": true,
  "query": {
    "bool": {
      "must": [
        { "range": { "created_at": { "gte": 1759276800000, "lt": 1761955200000 } } },
        { "term": { "environment": "prod" } },
        // + optionally {"terms": {"agent_id": ["a1","a2",...]}}
      ],
    },
  },
}
// sku_count = hits.total.value
```

2. Billed minutes — SUM_SCRIPT (ceil per call)

```jsonc
{
  "size": 0,
  "track_total_hits": true,
  "query": {
    "bool": {
      "must": [
        { "range": { "created_at": { "gte": 1759276800000, "lt": 1761955200000 } } },
        { "term": { "environment": "prod" } },
      ],
    },
  },
  "aggs": {
    "result": {
      "sum": {
        "script": {
          "source": "Math.ceil((doc.containsKey('duration_seconds') && !doc['duration_seconds'].empty ? doc['duration_seconds'].value : 0) / 60.0)",
          "lang": "painless",
        },
      },
    },
  },
}
// sku_count = aggregations.result.value (already summed ceils)
```

3. SMS sent — nested VALUE_COUNT (`tool_logs_v2`)

```jsonc
{
  "size": 0,
  "track_total_hits": true,
  "query": {
    "bool": {
      "must": [
        { "term": { "environment": "prod" } },
        // + optionally team terms as above
      ],
    },
  },
  "aggs": {
    "result": {
      "nested": { "path": "tool_logs_v2" },
      "aggs": {
        "filtered": {
          "filter": {
            "bool": {
              "must": [
                { "term": { "tool_logs_v2.name": "send_sms" } },
                { "term": { "tool_logs_v2.success": true } },
                {
                  "range": {
                    "tool_logs_v2.timestamp": {
                      "gte": 1759276800000,
                      "lt": 1761955200000,
                    },
                  },
                },
              ],
            },
          },
          "aggs": { "count": { "value_count": { "field": "tool_logs_v2.name" } } },
        },
      },
    },
  },
}
// sku_count = aggregations.result.filtered.count.value
```

Seeding (defaults)

- Migration seeds three SKUs per org (`0061_seed_default_billing_skus.py`).
- All seeded SKUs default to `environment=prod` and `requires_team_scope=true`.
- Prices are null by default (appear in cards; add a price to surface in table).

Add/Modify a SKU (server-side)

- Set/Update a `BillingSKU` row per org:
  - `sku_code`, `name`, `ticket_medium`, `unit_name`
  - `price_usd_per_unit` (null for card-only)
  - `query_key` (choose from the hardened set)
  - `query_spec` (see schema above)
- Tips:
  - Always include an `environment` filter in `must`.
  - Use `nested_path` only when aggregating nested fields; put time `range` on the nested `time_field`.
  - For team-limited metrics, keep `requires_team_scope=true`.

Frontend Notes

- The page is gated to Giga employees in the sidebar.
- The table shows only SKUs with a non-null price; cards always render the three totals.
- Currency formatting happens client-side; server returns strings for money fields.

Troubleshooting

- Empty team → 0 results by design (compiler injects a no-match term).
- Month boundaries are UTC: cycle is `[start_ms, end_ms)` computed from `{year, month}`.
