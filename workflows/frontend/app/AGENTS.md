# Frontend App Architecture

## Entity Definitions → `app/entities`

All entity-specific code belongs in `app/entities/<entity>/`.

Includes: `apis`, `types`, `enums`, `state`, `utils`, `constants`, entity-specific components.

Each entity has its own folder:

- `app/entities/agents`
- `app/entities/tickets`
- `app/entities/knowledgebases`
- `app/entities/phonenumbers`

Do **not** add entity-level definitions inside `app/(dashboard)/<entity>/hooks` or `app/(dashboard)/<entity>/utils`.
Those subfolders are deprecated — they exist only until migrated into `app/entities`.
When touching code there, move it to `app/entities` and update imports.

## Shared Business Logic → `app/shared`

Reusable logic not tied to a specific entity belongs in `app/shared`.
If it is tied to an entity, it belongs in `app/entities`.

## When Adding a New Entity Definition

1. Create or use the entity folder under `app/entities/<entity>/`.
2. Move all dependent definitions into the entity folder.
3. Update all imports.
