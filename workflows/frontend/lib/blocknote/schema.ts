/**
 * BlockNote Schema Definition with Full TypeScript Support
 *
 * This file provides properly typed custom schema definitions for BlockNote.
 * It follows the BlockNote documentation for custom schemas with TypeScript.
 *
 * Usage:
 * - Import `appSchema` for use with `useCreateBlockNote`
 * - Import type aliases like `AppBlockNoteEditor`, `AppBlock` for typed references
 * - Use `appBlockSchema`, `appInlineContentSchema`, `appStyleSchema` for schema type refs
 */

import {
  BlockNoteSchema,
  defaultBlockSpecs,
  defaultInlineContentSpecs,
  defaultStyleSpecs,
  InlineContent,
  PartialInlineContent,
  StyledText,
} from '@blocknote/core';

// Import the specs from the centralized specs file (no circular dependency)
import { Mention, Action, CommentBlock } from './specs';

// Re-export helpers - getVariableStoreKeys from agentHelpers (avoids circular deps)
export { getVariableStoreKeys } from './agentHelpers';
export { getCreateCodeBlockMenuItem } from './specs';

// Re-export Comment helpers (these need the typed editor, so they stay in the component file)
export {
  setupCommentNavigation,
  getCommentSlashMenuItem,
} from '@/components/Markdown/components/Comment';

// =============================================================================
// Block Specs (without video, file, audio, image)
// =============================================================================

// Extract just the block specs we want (removing media blocks)
const { video, file, audio, image, ...remainingBlockSpecs } = defaultBlockSpecs;

/**
 * Custom block specs for the app editor
 * Includes default blocks (minus media) plus custom comment block
 */
export const appBlockSpecs = {
  ...remainingBlockSpecs,
  comment: CommentBlock,
} as const;

/**
 * Custom inline content specs for the app editor
 * Includes default inline content plus mention and action
 */
export const appInlineContentSpecs = {
  ...defaultInlineContentSpecs,
  mention: Mention,
  action: Action,
} as const;

/**
 * Style specs (using defaults)
 */
export const appStyleSpecs = defaultStyleSpecs;

// =============================================================================
// Schema Creation
// =============================================================================

/**
 * The main BlockNote schema for the app
 * Use this with `useCreateBlockNote` for a properly typed editor
 */
export const appSchema = BlockNoteSchema.create({
  blockSpecs: appBlockSpecs,
  inlineContentSpecs: appInlineContentSpecs,
  styleSpecs: appStyleSpecs,
});

// =============================================================================
// Schema Type Aliases (derived from the schema)
// =============================================================================

/**
 * The app's block schema type
 */
export type AppBlockSchema = typeof appSchema.blockSchema;

/**
 * The app's inline content schema type
 */
export type AppInlineContentSchema = typeof appSchema.inlineContentSchema;

/**
 * The app's style schema type
 */
export type AppStyleSchema = typeof appSchema.styleSchema;

// =============================================================================
// Editor and Block Type Aliases
// =============================================================================

/**
 * The typed BlockNote editor for this application.
 * This is the type you should use when referencing the editor.
 */
export type AppBlockNoteEditor = typeof appSchema.BlockNoteEditor;

/**
 * A typed Block for this application.
 * Use this when working with document blocks.
 */
export type AppBlock = typeof appSchema.Block;

/**
 * A typed PartialBlock for this application.
 * Use this when inserting or updating blocks.
 */
export type AppPartialBlock = typeof appSchema.PartialBlock;

/**
 * Typed inline content for this application.
 */
export type AppInlineContent = InlineContent<AppInlineContentSchema, AppStyleSchema>;

/**
 * Typed partial inline content for insertion.
 */
export type AppPartialInlineContent = PartialInlineContent<AppInlineContentSchema, AppStyleSchema>;

// =============================================================================
// Specific Block and Content Types
// =============================================================================

/**
 * Mention inline content props
 */
export interface MentionProps {
  mention: string;
}

/**
 * Action inline content props
 */
export interface ActionProps {
  actionName: string;
}

/**
 * A mention inline content type for insertion
 */
export type MentionInlineContent = {
  type: 'mention';
  props: MentionProps;
};

/**
 * An action inline content type for insertion
 */
export type ActionInlineContent = {
  type: 'action';
  props: ActionProps;
};

/**
 * Comment block for insertion
 */
export type CommentPartialBlock = {
  type: 'comment';
  content?: string | AppPartialInlineContent[];
};

// =============================================================================
// Text Content Helper Types
// =============================================================================

/**
 * Styled text content type - uses BlockNote's native StyledText with our style schema.
 */
export type AppStyledText = StyledText<AppStyleSchema>;

/**
 * Helper type for content that can be text, mention, or action
 */
export type BlockContentItem = AppStyledText | MentionInlineContent | ActionInlineContent;

// =============================================================================
// Block Type Constants
// =============================================================================

/**
 * Enum for BlockNote block types.
 * Values match BlockNote's string literals for type compatibility.
 */
export enum BlockType {
  PARAGRAPH = 'paragraph',
  HEADING = 'heading',
  BULLET_LIST_ITEM = 'bulletListItem',
  NUMBERED_LIST_ITEM = 'numberedListItem',
  CHECK_LIST_ITEM = 'checkListItem',
  TABLE = 'table',
  CODE_BLOCK = 'codeBlock',
  COMMENT = 'comment',
}

// =============================================================================
// Type Guards
// =============================================================================

/**
 * Type guard to check if a block is a comment block
 */
export const isCommentBlock = (block: { type: string }): block is { type: 'comment' } & AppBlock =>
  block.type === 'comment';

/**
 * Type guard for text content
 */
export const isTextContent = (content: unknown): content is AppStyledText =>
  typeof content === 'object' &&
  content !== null &&
  'type' in content &&
  (content as { type: string }).type === 'text';

/**
 * Type guard to check if inline content is a mention
 */
export const isMentionContent = (content: unknown): content is MentionInlineContent =>
  typeof content === 'object' &&
  content !== null &&
  'type' in content &&
  (content as { type: string }).type === 'mention';

/**
 * Type guard to check if inline content is an action
 */
export const isActionContent = (content: unknown): content is ActionInlineContent =>
  typeof content === 'object' &&
  content !== null &&
  'type' in content &&
  (content as { type: string }).type === 'action';

// =============================================================================
// Block Array Helper Types
// =============================================================================

/**
 * Type for arrays of blocks (editor.document type)
 */
export type AppDocument = AppBlock[];

/**
 * Type for cursor position
 */
export type AppTextCursorPosition = {
  block: AppBlock;
  prevBlock: AppBlock | undefined;
  nextBlock: AppBlock | undefined;
};

// =============================================================================
// BlockNote Data Interfaces
// =============================================================================

/**
 * BlockNote document data structure.
 * Used for storing and passing around BlockNote content.
 */
export interface BlockNoteData {
  name: string;
  blocks: AppPartialBlock[];
  has_diff_changes: boolean;
}

/**
 * Extended BlockNote data for scenarios with shared-policy metadata.
 */
export interface ScenarioBlockNoteData extends BlockNoteData {
  is_shared?: boolean;
  template_id?: string;
  version_id?: string;
}
