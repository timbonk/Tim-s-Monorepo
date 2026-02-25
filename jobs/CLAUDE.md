# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Local Development

- **Local execution:** Set `ENV=local` when running Modal commands locally
- **Modal deployment:** Use `modal deploy --env=dev` or `modal deploy --env=main` for individual services

## Code Style

- **Imports:** Use absolute imports from the project root, organize imports alphabetically
- **Formatting:** Follow PEP 8 conventions
- **Types:** Use type hints for function parameters and return values
- **Error handling:** Use try/except blocks with specific exceptions and proper logging
- **Documentation:** Document functions with docstrings and meaningful comments
- **Naming:** Use snake_case for variables and functions, PascalCase for classes
- **Logging:** Use the project's logger module for consistent logging throughout

## Modal Functions

- **Always use `@conditional_modal()`** instead of `@app.function()` for async Modal functions
- `@conditional_modal()` provides automatic HTTP session cleanup via `HTTPClientManager.close_all()` on function exit
- It also handles local/preview environment execution (runs directly without Modal)
- Supports: `image`, `secrets`, `timeout`, `schedule`, `proxy` parameters
- Location: `utils/conditional_modal.py`

```python
# Good - uses conditional_modal for automatic cleanup
from utils.conditional_modal import conditional_modal

@conditional_modal(app, image=image, secrets=secrets, timeout=1800, schedule=modal.Cron("*/30 * * * *"))
async def my_cron_job():
    ...

# Bad - direct @app.function() won't clean up HTTP sessions
@app.function(image=image, secrets=secrets, timeout=1800)
async def my_function():
    ...
```

## Git Workflow

- Always make PRs to the `dev` branch, not directly to main
- Format branch names as `name/ENG-XXXX-short-description`

## Security

- **NEVER log secrets, tokens, or credentials** - not even partially. This includes API keys, JWTs, installation tokens, access keys, etc.

