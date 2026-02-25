/**
 * High-level BlockNote <-> Markdown conversion functions.
 *
 * These are the main entry points for converting between BlockNote blocks
 * and markdown. They handle all custom syntax: // comments, {@mentions}, {actions()}.
 */

import {
  createServerEditor,
  type ServerBlock,
  type ServerPartialBlock,
} from './serverBlocknoteSchema';
import { processCommentBlocks, processBlocksWithCustomInlineContent } from './markdownToBlocks';

/**
 * Convert BlockNote blocks to markdown.
 *
 * Comment blocks are rendered with "// " prefix via the schema's toExternalHTML.
 * Mentions render as {@name}, actions render as {name()}.
 */
export const blocksToMarkdown = async (blocks: ServerPartialBlock[]): Promise<string> => {
  const editor = createServerEditor();
  return editor.blocksToMarkdownLossy(blocks);
};

/**
 * Convert markdown to BlockNote blocks.
 *
 * Handles custom syntax:
 * - "// " prefixed lines become comment blocks
 * - {@name} becomes mention inline content
 * - {name()} becomes action inline content
 */
export const markdownToBlocks = async (
  markdown: string,
  availableMentions?: string[],
  availableActions?: string[],
): Promise<ServerBlock[]> => {
  const editor = createServerEditor();
  const blocks = await editor.tryParseMarkdownToBlocks(markdown);

  // Post-process: convert "// " paragraphs to comment blocks
  const withComments = processCommentBlocks(blocks);

  // Post-process: convert {@mentions} and {actions()} to inline content
  const withInlineContent = processBlocksWithCustomInlineContent({
    blocks: withComments,
    availableMentions: availableMentions,
    availableActions: availableActions,
  });

  return withInlineContent as ServerBlock[];
};
