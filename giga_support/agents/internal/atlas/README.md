# Atlas (Chat with Stats) Internal Agent

Atlas is an internal agent template for analyzing ticket data through Elasticsearch aggregations and Python analytics. It replaces the standalone `talk_to_stats` endpoint.

## Overview

Atlas provides statistical insights and aggregate metrics about customer support tickets across different mediums (chat, email, voice) using:
- **Elasticsearch aggregations** for fast queries
- **Python execution** with numpy, pandas, scipy, and matplotlib for advanced analytics
- **Chart generation** with base64-encoded images
- **User-specific rules** for personalized analysis

## Architecture

### Provisioning
- Auto-provisioned when an organization config is first accessed
- Template ID stored in `OrgConfig.atlas_template_id`
- Per-org `atlas_secret` auto-generated for server-to-server authentication
- One internal template per organization

### Components

```
agents/internal/atlas/
├── __init__.py
├── main.py              # create_or_get_atlas_template()
├── prompt.py            # System prompts for chat/email/voice
├── user_rules.py        # Helper for user-specific rules
└── tools/
    ├── query_elastic.py # Elasticsearch query tool
    └── run_python.py    # Python execution tool
```

### Tools

#### 1. query_ticket_data
- Executes Elasticsearch aggregations via **giga_support proxy endpoint**
- Read-only access to ticket indices
- Automatically scoped to org_id and ticket_medium (server-side)
- Returns aggregation results as JSON
- **Security**: Index name constructed server-side to prevent org isolation bypass

#### 2. run_python_code
- Executes Python code with pre-imported libraries (numpy, pandas, scipy, matplotlib)
- Uses `query_es(query_dict)` wrapper function to query Elasticsearch
- All ES queries proxied through **giga_support** for security
- Chart generation support with base64 encoding
- Print output captured by code executor

## Ticket Mediums

Atlas uses different system prompts for each ticket medium:
- **chat**: Default prompt using the `conversation_id` field
- **email**: Email-specific prompt using the `conversation_id` field
- **voice**: Streamlined prompt focusing on call data

## Dynamic Context

Atlas initialization code automatically fetches and injects into the variable store:
- Current time and datetime
- Unique status values
- Unique ticket types (chat/email only)
- Unique transfer reasons
- Elasticsearch index mapping
- Index name for the org and medium
- `ticket_medium` from initialization values

## Chart Generation

Charts are generated via the `run_python_code` tool:

```python
# Example chart generation
import matplotlib.pyplot as plt
import base64
import io

# ... create chart with plt ...

# Save to base64
buf = io.BytesIO()
plt.savefig(buf, format='png', bbox_inches='tight')
buf.seek(0)
chart_base64 = 'data:image/png;base64,' + base64.b64encode(buf.read()).decode()
plt.close()

return {
    'chart_base64': chart_base64,
    'description': 'Chart showing ticket distribution'
}
```

Charts are automatically displayed to the user via the WebSocket connection.

## Testing

```python
# Test Atlas provisioning
from agents.internal.atlas.main import create_or_get_atlas_template

template_id = create_or_get_atlas_template(org_id="test-org")
print(f"Created Atlas template: {template_id}")

# Test with different ticket mediums
for medium in ["chat", "email", "voice"]:
    template_id = create_or_get_atlas_template(org_id="test-org", ticket_medium=medium)
    print(f"Template for {medium}: {template_id}")
```

## Configuration

### LLM Model
- Uses **GPT-5** (`VoiceLLMOptions.GPT_5`)
- Optimized for data analysis and Python code generation
- Note: Claude 4.5 extended thinking not yet supported for chat agents

### Inactivity
- Disabled (no automatic timeout or follow-up messages)

### Agent Type
- **MULTI_MODAL**: Supports both chat and voice channels

## Troubleshooting

### "Template not provisioned"
- Atlas auto-provisions when org config is accessed
- Manually trigger: `create_or_get_atlas_template(org_id)`

### "Elasticsearch connection failed"
- Check ES credentials in vault (in giga_support service)
- Verify READ_ONLY_ELASTIC_API_KEY is set
- Ensure atlas_secret is valid in OrgConfig
- Verify `/agents/tools/atlas_init` endpoint is accessible

### "Tool authentication failed"
- Verify atlas_secret was auto-generated for the org
- Check `/agents/tools/query_elastic` endpoint is accessible
- Ensure POLICY_BACKEND_URL is correctly configured in agents service

### "Chart not displaying"
- Verify chart_base64 is in store_updates
- Check base64 encoding is valid
- Ensure frontend renders data URI images

## Security

### Architecture
- **Elasticsearch Proxy**: All ES queries (including initialization) proxied through `giga_support` (agents service never holds ES credentials)
- **Server-to-Server Auth**: `atlas_secret` per-org bearer token for tool and initialization authentication
- **Org Isolation**: Index names constructed server-side in `giga_support` (client only provides `ticket_medium`)
- **Read-only ES access**: Uses READ_ONLY_ELASTIC_API_KEY in giga_support
- **No individual document access**: Only aggregations allowed (tools enforce this)
- **PropelAuth validation**: User authentication at chat initialization

### Security Flow
1. Frontend → PropelAuth token → agents service `/initialize`
2. Agents service validates PropelAuth → resolves org_id
3. **Initialization code** → `atlas_secret` → giga_support `/tools/atlas_init` (single call returns all init data)
4. **Tool execution** → `atlas_secret` → giga_support `/tools/query_elastic` (queries ES)
5. giga_support validates `atlas_secret` → constructs `index_name` → queries ES
6. Results returned to agents service → sent to frontend via WebSocket

## Performance

- **Elasticsearch queries**: Fast aggregations, avoid retrieving individual documents
- **Python execution**: Limited execution time, optimize loops
- **Chart generation**: Keep charts reasonably sized (<2MB)
- **Caching**: Consider caching frequent queries in frontend

## Architecture Details

### Service Communication
```
Frontend (PropelAuth token)
    ↓
agents service (/initialize + WebSocket)
    ↓ (initialization code - single call)
giga_support (/agents/tools/atlas_init)
    ↓ (with atlas_secret)
Elasticsearch (fetches mapping, unique values, timestamps)
    ↓ (returns all init data)
agents service (merges into variable store)

agents service (tool execution)
    ↓
giga_support (/agents/tools/query_elastic)
    ↓ (with atlas_secret)
Elasticsearch (READ_ONLY_ELASTIC_API_KEY)
```

### Why Proxy Through giga_support?
1. **Security**: ES credentials stay in giga_support only (agents service never holds them)
2. **Org Isolation**: Server-side index name construction prevents spoofing
3. **Consistency**: Same pattern as Copilot tools
4. **Auditability**: All ES queries (init & tools) logged in giga_support
5. **Simplified Initialization**: Single endpoint call returns all initialization data at once

### Index Naming Conventions
- **Voice**: `calls_{org_id}_read` (read alias spanning all rollover indices)
- **Chat**: `chat_tickets_{org_id}` (direct index, not yet migrated to aliases)
- **Email**: `email_tickets_{org_id}` (direct index, not yet migrated to aliases)

Client provides `ticket_medium`, server constructs full index/alias name.
