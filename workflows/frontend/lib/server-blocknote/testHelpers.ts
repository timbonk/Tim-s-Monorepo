/**
 * Test helpers for BlockNote E2E conversion testing.
 *
 * Note: Block helpers (paragraph, heading, etc.) are intentionally omitted.
 * Use inline object literals in tests instead - see e2e.spec.ts for examples.
 */

import {
  blocksToMarkdown,
  markdownToBlocks,
  type ServerBlock,
  type ServerPartialBlock,
} from './index';

// Re-export types for tests
export type { ServerBlock, ServerPartialBlock };

/**
 * Round-trip: Blocks -> Markdown -> Blocks
 * Returns the blocks after converting to markdown and back.
 * Accepts partial blocks (without id/props) for convenience - this matches
 * how blocks are typically created programmatically.
 */
export const roundTripBlocksToMarkdown = async (
  blocks: ServerPartialBlock[],
): Promise<{ markdown: string; resultBlocks: ServerBlock[] }> => {
  const markdown = await blocksToMarkdown(blocks);
  const resultBlocks = await markdownToBlocks(markdown);
  return { markdown, resultBlocks };
};

/**
 * Round-trip: Markdown -> Blocks -> Markdown
 * Returns the markdown after converting to blocks and back.
 */
export const roundTripMarkdownToBlocks = async (
  markdown: string,
): Promise<{ blocks: ServerBlock[]; resultMarkdown: string }> => {
  const blocks = await markdownToBlocks(markdown);
  const resultMarkdown = await blocksToMarkdown(blocks);
  return { blocks, resultMarkdown };
};

/**
 * Normalize blocks for comparison by removing auto-generated IDs.
 * This allows comparing blocks by structure rather than identity.
 */
export const normalizeBlocks = (blocks: ServerBlock[]): ServerPartialBlock[] =>
  blocks.map((block) => {
    const { id, ...rest } = block;
    return {
      ...rest,
      children: block.children ? normalizeBlocks(block.children) : [],
    };
  }) as ServerPartialBlock[];

/**
 * Normalize markdown for comparison by trimming trailing
 * whitespace per line and leading/trailing newlines.
 */
export const normalizeMarkdown = (markdown: string): string =>
  markdown
    .split('\n')
    .map((line) => line.trimEnd())
    .join('\n')
    .trim();

// =============================================================================
// INLINE CONTENT HELPERS
// These create inline content items for use within blocks.
// =============================================================================

/** Helper to create styled text inline content. */
export const styledText = (
  text: string,
  styles: {
    bold?: boolean;
    italic?: boolean;
    underline?: boolean;
    strike?: boolean;
    code?: boolean;
    textColor?: string;
    backgroundColor?: string;
  } = {},
) => ({ type: 'text' as const, text, styles });

/** Helper to create a link inline content. */
export const link = (content: string, href: string) => ({
  type: 'link' as const,
  content,
  href,
});

/** Helper to create a mention inline content. Renders as {@variableName} in Markdown. */
export const mention = (variableName: string) => ({
  type: 'mention' as const,
  props: { mention: variableName },
});

/** Helper to create an action inline content. Renders as {actionName()} in Markdown. */
export const action = (actionName: string) => ({
  type: 'action' as const,
  props: { actionName },
});
