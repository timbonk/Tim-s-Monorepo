/**
 * Server-side BlockNote Utilities
 *
 * This module provides headless BlockNote utilities for markdown round-trip operations.
 * Uses // comments, {@mention}, and {action()} syntax for markdown compatibility.
 *
 * For app/agent BlockNote (with React components), see lib/blocknote.
 */

// High-level conversion API
export { blocksToMarkdown, markdownToBlocks } from './converters';

// Markdown Validator
export {
  validateForMarkdown,
  type ValidationError,
  type ValidationResult,
} from './markdownValidator';

// Types
export { type ServerBlock, type ServerPartialBlock } from './serverBlocknoteSchema';

// Advanced: direct editor access (for special cases)
export { createServerEditor } from './serverBlocknoteSchema';
