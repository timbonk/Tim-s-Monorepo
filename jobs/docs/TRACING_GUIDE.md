# Tracing Guide for Jobs Service

This guide explains how to use the OpenTelemetry tracing decorators across all jobs in the jobs service.

## Quick Start

The `@trace_function` decorator automatically creates spans for your functions:

```python
from tracing_utils import trace_function, add_span_attributes

@trace_function(span_name="my_operation")
async def my_function():
    # Add custom attributes to the span
    add_span_attributes(user_id="123", operation_type="process")

    # Your function logic here
    result = await do_work()
    return result
```

## Decorator Parameters

### `span_name` (optional)
Custom name for the span. If not provided, uses the function name.

```python
@trace_function(span_name="custom_operation")
async def my_func():
    pass
```

### `attributes` (optional)
Static attributes to add to the span.

```python
@trace_function(
    span_name="database_query",
    attributes={"db.system": "elasticsearch", "db.operation": "search"}
)
async def query_database():
    pass
```

### `record_exception` (optional, default=True)
Whether to automatically record exceptions in the span.

```python
@trace_function(span_name="risky_operation", record_exception=True)
async def might_fail():
    # Exceptions are automatically recorded in the span
    raise ValueError("Something went wrong")
```

## Adding Dynamic Attributes

Use `add_span_attributes()` to add attributes dynamically during execution:

```python
@trace_function(span_name="process_user")
async def process_user(user_id: str):
    add_span_attributes(
        user_id=user_id,
        processing_stage="validation"
    )

    # ... do validation ...

    add_span_attributes(processing_stage="complete")
```

## Nested Spans

Decorators automatically create parent-child relationships:

```python
@trace_function(span_name="parent_operation")
async def parent():
    result1 = await child1()  # Creates child span
    result2 = await child2()  # Creates another child span
    return result1 + result2

@trace_function(span_name="child1")
async def child1():
    return "result1"

@trace_function(span_name="child2")
async def child2():
    return "result2"
```

This creates a trace hierarchy:
```
parent_operation (total time)
├─ child1 (time for child1)
└─ child2 (time for child2)
```

## Error Handling

Exceptions are automatically recorded in spans when `record_exception=True` (default):

```python
@trace_function(span_name="safe_operation")
async def my_func():
    try:
        await risky_operation()
    except Exception as e:
        # Exception is already recorded in span
        # Handle error gracefully
        return fallback_value()
```

## Manual Span Control

If you need more control, you can access the current span:

```python
from tracing_utils import get_current_span

@trace_function(span_name="my_operation")
async def my_func():
    span = get_current_span()

    # Check if span is recording
    if span.is_recording():
        span.set_attribute("custom_key", "custom_value")
        span.add_event("important_event", {"detail": "value"})
```

## Best Practices

1. **Use descriptive span names**: Choose names that clearly indicate what the function does
   ```python
   @trace_function(span_name="fetch_user_profile")  # Good
   @trace_function(span_name="process")  # Bad
   ```

2. **Add meaningful attributes**: Include context that helps debugging
   ```python
   add_span_attributes(
       user_id=user_id,
       operation_type="create",
       resource_count=len(resources)
   )
   ```

3. **Don't over-instrument**: Only trace functions that are:
   - Entry points (API handlers, job functions)
   - Major operations (LLM calls, database queries, external API calls)
   - Known bottlenecks

4. **Keep attribute values simple**: Use strings, numbers, or booleans
   ```python
   add_span_attributes(count=10)  # Good
   add_span_attributes(data=complex_object)  # Bad
   ```

## Examples in Session Analysis

### Main Job Function (already implemented)
```python
@conditional_modal(app=app, image=image, secrets=secrets, timeout=600)
@trace_function(span_name="session_analysis")
async def analyze_session(request: SessionAnalysisRequest):
    add_span_attributes(
        call_id=request.id,
        org_id=request.org_id or "unknown",
        medium=request.medium.value if request.medium else "unknown",
        index=request.es_index,
    )
    await SessionAnalysisService.run(request)
```

### Adding Tracing to Other Functions
```python
@trace_function(span_name="backfill_sessions")
async def session_analysis_backfill():
    add_span_attributes(environment=os.getenv("ENV"))
    return await run_session_analysis_backfill(hours_back=1)
```

## Viewing Traces

After deployment, view traces in SigNoz:
1. Go to SigNoz dashboard
2. Navigate to "Traces" section
3. Filter by `service.name = "jobs"`
4. Filter by `deployment.environment = "dev"` or `"prod"`
5. Look for spans with name "session_analysis"

You'll see:
- Total execution time
- Time spent in each phase (fetch_tags, main_llm_analysis, etc.)
- Automatic LLM call spans (from LiteLLM auto-instrumentation)
- Automatic Elasticsearch query spans (from ES auto-instrumentation)
- Any errors with full stack traces
