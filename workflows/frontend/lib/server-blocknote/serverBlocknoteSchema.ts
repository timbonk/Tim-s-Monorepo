/**
 * Server-side BlockNote Schema and Conversion Utilities
 *
 * This module provides the custom BlockNote schema with markdown-compatible
 * blocks and inline content types, plus utilities for converting between
 * markdown text patterns and BlockNote inline content.
 */

import {
  BlockNoteSchema,
  BlockNoteEditor,
  defaultBlockSpecs,
  defaultInlineContentSpecs,
  createInlineContentSpec,
  createBlockSpec,
} from '@blocknote/core';

// Re-export conversion utilities (separated for testing without @blocknote imports)
export {
  convertMentionsInContent,
  convertActionsInContent,
  processBlocksWithCustomInlineContent,
} from './markdownToBlocks';

// ============================================================
// 1. SPEC DEFINITIONS (Core-only, no React)
// ============================================================

/**
 * Mention inline content - renders as {@variableName}
 */
export const MentionSpec = createInlineContentSpec(
  {
    type: 'mention' as const,
    propSchema: {
      mention: { default: 'Unknown' },
    },
    content: 'none' as const,
  },
  {
    render: (inlineContent) => {
      const span = document.createElement('span');
      span.textContent = `{@${inlineContent.props.mention}}`;
      return { dom: span };
    },
  },
);

/**
 * Action inline content - renders as {actionName()}
 */
export const ActionSpec = createInlineContentSpec(
  {
    type: 'action' as const,
    propSchema: {
      actionName: { default: 'Unknown' },
    },
    content: 'none' as const,
  },
  {
    render: (inlineContent) => {
      const span = document.createElement('span');
      span.textContent = `{${inlineContent.props.actionName}()}`;
      return { dom: span };
    },
  },
);

/**
 * Comment block - for internal notes, supports inline content
 * Renders as "// content" in markdown
 */
export const CommentBlockSpec = createBlockSpec(
  {
    type: 'comment' as const,
    content: 'inline' as const,
    propSchema: {},
  },
  {
    render: () => {
      const div = document.createElement('div');
      return { dom: div, contentDOM: div };
    },
    toExternalHTML: () => {
      // Render with "// " prefix for markdown conversion
      const wrapper = document.createElement('p');
      const prefix = document.createTextNode('// ');
      const contentSpan = document.createElement('span');
      wrapper.appendChild(prefix);
      wrapper.appendChild(contentSpan);
      return { dom: wrapper, contentDOM: contentSpan };
    },
  },
);

// ============================================================
// 2. SCHEMA CREATION
// ============================================================

// Remove media block specs (image, video, audio, file)
const { image, video, audio, file, ...filteredBlockSpecs } = defaultBlockSpecs;

/**
 * Custom BlockNote schema with:
 * - Default blocks (minus image, video, audio, file)
 * - Custom comment block
 * - Default inline content specs
 * - Custom mention and action inline content
 */
export const customSchema = BlockNoteSchema.create({
  blockSpecs: {
    ...filteredBlockSpecs,
    comment: CommentBlockSpec,
  },
  inlineContentSpecs: {
    ...defaultInlineContentSpecs,
    mention: MentionSpec,
    action: ActionSpec,
  },
});

// ============================================================
// 2b. TYPE EXPORTS (derived from schema)
// ============================================================

/** The server schema type */
export type ServerSchema = typeof customSchema;

/** Block type for server-side operations */
export type ServerBlock = typeof customSchema.Block;

/** Partial block type for creating/inserting blocks */
export type ServerPartialBlock = typeof customSchema.PartialBlock;

/** Mention inline content type */
export type ServerMentionInlineContent = {
  type: 'mention';
  props: { mention: string };
};

/** Action inline content type */
export type ServerActionInlineContent = {
  type: 'action';
  props: { actionName: string };
};

// ============================================================
// 3. SERVER EDITOR FACTORY
// ============================================================

/**
 * Creates a server-side BlockNote editor with custom schema.
 * Uses _headless mode for server/test environments without DOM.
 *
 * TODO: Switch to @blocknote/server-util when upgrading BlockNote.
 * See TODO.txt for details on the version mismatch issue.
 */
export const createServerEditor = () => {
  return BlockNoteEditor.create({
    schema: customSchema,
    _headless: true,
  });
};
