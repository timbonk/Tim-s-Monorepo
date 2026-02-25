# BlockNote - App/Agent Schema

This directory contains the BlockNote schema and utilities for the **editor UI** and **agent markdown export**.

## Purpose

- Powers the rich text editor in the application
- Exports markdown for agent consumption (one-way conversion)
- Uses React component specs for rendering in the browser

## Markdown Format

Custom inline content renders as:

- Mentions: `@variableName`
- Actions: `actionName()`

## Key Files

- `schema.ts` - Main app schema with full TypeScript types
- `specs.tsx` - React component specs for editor rendering
- `blocksToMarkdown.spec.ts` - Tests for agent markdown export

## Usage

```typescript
import { appSchema, AppPartialBlock } from '@/lib/blocknote';
```

## Related

For server-side git storage with round-trip support, see `lib/server-blocknote/`.
