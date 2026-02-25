# Elasticsearch Infrastructure

## Overview

This document describes the Elasticsearch infrastructure for storing and querying call data using Index Lifecycle Management (ILM) with a three-tier storage architecture.

### What We Store
- **Call data**: Voice call transcripts, metadata, analytics, and logs
- **Retention**: Indefinite (Hot → Warm → Frozen)

### Architecture
- **Alias-based**: All operations use aliases, never direct index names
- **ILM-managed**: Automatic rollover and lifecycle transitions
- **Three-tier storage**: Hot (SSD) → Warm (SSD/HDD) → Frozen (S3 searchable snapshots)

---

## Call Index Naming Conventions

### Backing Indices
```
calls_<org_id>-000001  # First rollover index
calls_<org_id>-000002  # Second rollover index
calls_<org_id>-000003  # Third rollover index
...
```

The suffix (`-000001`, `-000002`, etc.) is automatically incremented by ILM on each rollover.

### Aliases

#### Write Alias (for indexing operations)
```
calls_<org_id>_write → calls_<org_id>-000003 (is_write_index: true)
```
- Points to the **current active** index
- Only one index can be the write index at a time
- Automatically updated on rollover

#### Read Alias (for search operations)
```
calls_<org_id>_read → [calls_<org_id>-000001, calls_<org_id>-000002, calls_<org_id>-000003]
```
- Points to **all** indices for the org (past and present)
- Allows querying across all time ranges
- Read-only (`is_write_index: false`)
- New rollover indices are automatically added via index template

### Why Rollover Suffixes?
- Enables ILM to create new indices automatically
- Prevents index growth beyond optimal size
- Allows old indices to transition to cheaper storage tiers
- Better query performance (smaller, more targeted indices)

---

## ILM Policy: `calls_hot_warm_delete`

### Full Policy

```json
{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_age": "30d",
            "max_size": "50gb",
            "max_docs": 5000000
          },
          "set_priority": {
            "priority": 100
          }
        }
      },
      "warm": {
        "min_age": "30d",
        "actions": {
          "readonly": {},
          "allocate": {
            "number_of_replicas": 0
          "shrink": {
            "number_of_shards": 1
          },
          "forcemerge": {
            "max_num_segments": 1
          },
          "set_priority": {
            "priority": 50
          }
        }
      },
      "frozen": {
        "min_age": "90d",
        "actions": {
          "searchable_snapshot": {
            "snapshot_repository": "s3_frozen_repo"
          }
        }
      }
    }
  }
}
```

### Phase Breakdown

#### Hot Phase (Day 0-60)
- **Location**: Hot tier nodes (SSD, high IOPS)
- **Rollover Triggers** (any condition met):
  - `max_age: "30d"` - 30 days since index creation
  - `max_size: "50gb"` - Index size reaches 50 GB
  - `max_docs: 5000000` - Index contains 5 million documents
- **Actions**: Creates new rollover index, moves write alias
- **Priority**: 100 (highest)

#### Warm Phase (Day 60-120)
- **Transition**: `min_age: "30d"` - 30 days after index rollover
- **Location**: Warm tier nodes (SSD/HDD, lower cost)
- **Actions**:
  - `readonly`: Prevents further writes
  - `allocate`: Moves to warm nodes, removes replicas (saves 50% storage)
  - `shrink`: Reduces to 1 shard (better for small indices)
  - `forcemerge`: Optimizes to 1 segment (faster searches)
- **Priority**: 50

#### Frozen Phase (Day 120+)
- **Transition**: `min_age: "90d"` - 90 days after index rollover
- **Location**: S3 bucket (`s3_frozen_repo`) as searchable snapshots
- **Actions**: Converts index to searchable snapshot (95% storage savings)
- **Retention**: Indefinite (data never deleted)
- **Query**: Still searchable via read alias (slower, but low cost)

### No Delete Phase
Data is retained indefinitely in frozen tier. This provides long-term compliance and analytics capabilities while keeping costs minimal.

---

## Component Templates

Component templates provide shared settings and mappings that are composed into per-org index templates.

### `calls_base_settings_{env}`

Shared index settings for all call indices.

```json
{
  "template": {
    "settings": {
      "index.lifecycle.name": "metrics_hot_warm_frozen_{env}",
      "number_of_shards": 1,
      "number_of_replicas": 1,
      "refresh_interval": "5s"
    }
  }
}
```

**Key Settings**:
- `index.lifecycle.name`: Attaches the ILM policy
- `number_of_shards: 1`: Single shard for most org indices (adequate for typical volumes)
- `number_of_replicas: 1`: One replica for high availability
- `refresh_interval: "5s"`: Balance between query freshness and indexing performance

### `calls_base_mappings_{env}`

Shared field mappings for all call indices.

```json
{
  "template": {
    "mappings": {
      // Full mappings from call_mapping.py
    }
  }
}
```

**Source**: Mappings are defined in `metrics/mapping/call_mapping.py` (`CALL_MAPPING` dictionary).

### Why Component Templates?

1. **DRY Principle**: Define settings/mappings once, reuse across all orgs
2. **Easy Updates**: Update component template → automatically applies to new indices
3. **Environment Separation**: `_dev`, `_prod` suffixes for different environments
4. **Reduced Cluster State**: More efficient than duplicating settings per org

---

## Per-Org Index Templates

Each org gets a dedicated index template that composes from the component templates.

### Template Structure

```json
{
  "index_patterns": ["calls_<org_id>-*"],
  "priority": 100,
  "composed_of": [
    "calls_base_settings_{env}",
    "calls_base_mappings_{env}"
  ],
  "template": {
    "settings": {
      "index.lifecycle.rollover_alias": "calls_<org_id>_write"
    },
    "aliases": {
      "calls_<org_id>_read": {
        "is_write_index": false
      }
    }
  }
}
```

### What It Does

1. **Matches Pattern**: Any index named `calls_<org_id>-000001`, `calls_<org_id>-000002`, etc.
2. **Inherits**: Pulls in settings and mappings from component templates
3. **Configures Rollover**: Sets `calls_<org_id>_write` as the rollover alias
4. **Auto-adds Read Alias**: Every new rollover index is automatically added to `calls_<org_id>_read`

### Template Creation

Per-org templates are created during org onboarding:
- New org signs up
- Bootstrap process creates the template
- First index (`calls_<org_id>-000001`) is created with write alias
- ILM manages rollover from there

---

## Aliases Explained

### Write Alias (`calls_<org_id>_write`)

**Purpose**: Single point of entry for all write operations.

**Behavior**:
- Points to exactly **one** index (the current active index)
- `is_write_index: true` - marks the index as writable
- Updated automatically by ILM on rollover
- Blocking on read alias (no writes allowed there)

**Example**:
```bash
# Before rollover
calls_acme_write → calls_acme-000001 (is_write_index: true)

# After rollover (automatic)
calls_acme_write → calls_acme-000002 (is_write_index: true)
```

### Read Alias (`calls_<org_id>_read`)

**Purpose**: Query all historical data for an org.

**Behavior**:
- Points to **all** indices for the org (past and present)
- `is_write_index: false` - blocks writes (read-only)
- New rollover indices are automatically added via index template
- Includes indices in all phases (hot, warm, frozen)

**Example**:
```bash
calls_acme_read → [
  calls_acme-000001,  # Frozen (S3)
  calls_acme-000002,  # Warm
  calls_acme-000003   # Hot (active)
]
```

### Why Separate Read/Write Aliases?

1. **Safety**: Prevents accidental writes to old indices
2. **Performance**: Write alias always points to the hot tier
3. **Flexibility**: Can query all data or just recent data
4. **ILM Compatibility**: Rollover requires a dedicated write alias

### How Rollover Updates Aliases

When ILM triggers a rollover:

1. **Create new index**: `calls_acme-000002` (auto-added to read alias via template)
2. **Update write alias**: Move from `-000001` to `-000002` (set `is_write_index: true`)
3. **Old index**: `-000001` remains in read alias, but not writable
4. **Application code**: No changes needed (still writes to `calls_acme_write`)

---

## Common Operations

### Check ILM Status for an Index

```bash
GET /calls_<org_id>-000001/_ilm/explain
```

**Response**:
```json
{
  "indices": {
    "calls_acme-000001": {
      "index": "calls_acme-000001",
      "managed": true,
      "policy": "metrics_hot_warm_delete_prod",
      "phase": "warm",
      "action": "forcemerge",
      "step": "forcemerge",
      "age": "65d"
    }
  }
}
```

### View Index Lifecycle Phase

```bash
GET /_cat/indices/calls_*?v&h=index,health,status,pri,rep,store.size,docs.count&s=index
```

### Check Which Indices Are in an Alias

```bash
GET /_cat/aliases/calls_<org_id>_read?v
```

**Response**:
```
alias              index                filter routing.index routing.search is_write_index
calls_acme_read    calls_acme-000001    -      -             -              false
calls_acme_read    calls_acme-000002    -      -             -              false
calls_acme_read    calls_acme-000003    -      -             -              false
```

### Manually Trigger Rollover (Emergency)

```bash
POST /calls_<org_id>_write/_rollover
```

**Note**: Only use in emergencies. ILM handles rollover automatically.

### View Cluster Health by Tier

```bash
GET /_cat/nodes?v&h=name,node.role,disk.used_percent,heap.percent

GET /_cat/allocation?v&h=node,shards,disk.indices,disk.used,disk.avail,disk.percent
```

---

## Troubleshooting

### Index Stuck in a Phase

**Symptom**: Index not transitioning to next phase after `min_age`.

**Check**:
```bash
GET /calls_<org_id>-000001/_ilm/explain
```

**Common Causes**:
1. **Warm/Frozen nodes not available**: Check `_cat/nodes` for nodes with `data: warm` attribute
2. **S3 repo not configured**: Check `GET /_snapshot/s3_frozen_repo`
3. **ILM disabled**: Check `GET /_cluster/settings` for `indices.lifecycle.poll_interval`

**Fix**:
```bash
# Retry failed step
POST /calls_<org_id>-000001/_ilm/retry
```

### Rollover Not Happening

**Symptom**: Index past 30 days but no rollover.

**Check**:
```bash
GET /calls_<org_id>_write/_ilm/explain
```

**Common Causes**:
1. **No write alias configured**: Check `index.lifecycle.rollover_alias` setting
2. **Write alias not set**: Ensure `is_write_index: true` on current index
3. **ILM not running**: Check `GET /_ilm/status`

**Fix**:
```bash
# Start ILM if stopped
POST /_ilm/start

# Manually trigger rollover (last resort)
POST /calls_<org_id>_write/_rollover
```

### Write Alias Errors

**Error**: `index [calls_acme_write] is closed`

**Cause**: Write alias pointing to a closed/frozen index.

**Fix**:
```bash
# Check alias status
GET /_cat/aliases/calls_acme_write?v

# If pointing to frozen index, manually update
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "calls_acme-000001",
        "alias": "calls_acme_write"
      }
    },
    {
      "add": {
        "index": "calls_acme-000002",
        "alias": "calls_acme_write",
        "is_write_index": true
      }
    }
  ]
}
```

### Direct GET Operations Failing

**Error**: `can't do a get request with [calls_acme_read] alias that points to multiple indices`

**Cause**: Trying to GET by ID from a multi-index alias.

**Fix**: Use search with term query instead (see [Application Code Usage](#application-code-usage) section).

### Mapping Field Type Issues

**Error**: Field type conflicts when querying across indices.

**Cause**: Old indices have different mappings than new indices (e.g., `status` as `text` vs `status.keyword`).

**Fix**:
1. **Query with field that exists in all indices**: Use `.keyword` subfield if available
2. **Wait for old indices to age out**: Old indices will eventually move to frozen/be less relevant
3. **Explicit field mapping in queries**: Specify field types in aggregations/sorting

---

## Monitoring & Alerts

### Key Metrics to Track

1. **ILM Execution Status**
   ```bash
   GET /_ilm/status
   ```
   Alert if: `operation_mode != "RUNNING"`

2. **Storage Usage by Tier**
   ```bash
   GET /_cat/allocation?v&s=node
   ```
   Alert if: Hot tier > 80% disk usage

3. **Rollover Health**
   ```bash
   GET /_cat/indices/calls_*?v&h=index,docs.count,store.size,creation.date.string
   ```
   Alert if: Any index > 30 days old and still in hot tier

4. **Failed ILM Steps**
   ```bash
   GET /*/_ilm/explain?only_errors=true
   ```
   Alert if: Any indices with `step_info.type: "error"`

5. **Write Alias Health**
   ```bash
   GET /_cat/aliases/calls_*_write?v
   ```
   Alert if: Any org missing write alias or multiple indices with `is_write_index: true`

### Recommended Alert Thresholds

- **Hot tier disk usage**: > 80% (scale up or accelerate rollover)
- **ILM errors**: > 0 indices (investigate immediately)
- **Index size**: > 60 GB in hot (might need to adjust rollover settings)
- **Rollover lag**: Index > 35 days old in hot (rollover stuck)

---

## Quick Reference

### Index Naming
```
calls_<org_id>-000001      # Backing indices
calls_<org_id>_write       # Write alias
calls_<org_id>_read        # Read alias
```

### Lifecycle Timeline
```
Day 0:   Index created in hot tier
Day 30:  Rollover to new index (or if 50GB/5M docs)
Day 60:  Move to warm tier (shrink, forcemerge, remove replicas)
Day 120: Move to frozen tier (S3 searchable snapshot)
Day ∞:   Retained indefinitely
```

### Storage Savings
```
Hot:    1 shard + 1 replica = 2x data
Warm:   1 shard + 0 replicas = 1x data (50% savings vs hot)
Frozen: S3 snapshot = ~0.05x data (95% savings vs hot)
```

### Common Commands
```bash
# View all call indices
GET /_cat/indices/calls_*?v

# Check ILM policy
GET /_ilm/policy/metrics_hot_warm_frozen_prod

# Explain ILM status for an index
GET /calls_<org_id>-000001/_ilm/explain

# View aliases for an org
GET /_cat/aliases/calls_<org_id>_*?v

# Search across all call data for an org
GET /calls_<org_id>_read/_search
```

---

## Related Files

- `metrics/elastic_client.py` - Elasticsearch client wrapper
- `metrics/mapping/call_mapping.py` - Field mappings (`CALL_MAPPING`)
- `metrics/constants.py` - Index name constants and helpers

