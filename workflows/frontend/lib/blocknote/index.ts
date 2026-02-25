/**
 * BlockNote Utilities
 *
 * This module exports utilities for working with BlockNote in the app.
 * For server-side/git round-trip utilities, see lib/server-blocknote.
 */

// App Schema and types
export {
  appSchema,
  type AppBlock,
  type AppPartialBlock,
  type MentionInlineContent,
  type ActionInlineContent,
} from './schema';

// Existing utilities
export { goToBlockById } from './goToBlockById';
