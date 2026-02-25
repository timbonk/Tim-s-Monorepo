# Server BlockNote - Git Round-Trip Schema

This directory contains the BlockNote schema and utilities for **server-side operations** and **git storage**.

## Purpose

- Headless BlockNote for server-side markdown conversion
- Designed for **bijection** (reliable round-trip): Blocks <-> Markdown <-> Blocks
- Uses core specs (no React dependencies)

## Markdown Format

Custom inline content uses brace syntax for unambiguous parsing:

- Mentions: `{@variableName}`
- Actions: `{actionName()}`

The brace wrapper distinguishes these from regular text patterns and enables reliable round-trip conversion.

## Key Files

- `serverBlocknoteSchema.ts` - Headless schema with core specs (defines render for Blocks→Markdown)
- `blocksToMarkdown.spec.ts` - Tests for Blocks→Markdown conversion
- `markdownToBlocks.ts` - Post-processing to convert text patterns to inline content (Markdown→Blocks)
- `markdownToBlocks.spec.ts` - Tests for Markdown→Blocks conversion
- `markdownValidator.ts` - Validates blocks before markdown conversion
- `e2e.spec.ts` - Round-trip tests verifying bijection properties

## Usage

```typescript
import { createServerEditor, processBlocksWithCustomInlineContent } from '@/lib/server-blocknote';
```

## Related

For the editor UI and agent export, see `lib/blocknote/`.
