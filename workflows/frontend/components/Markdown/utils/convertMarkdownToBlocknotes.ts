import { convertMentionsInContent } from './convertMentionsInMarkdown';
import { Agent } from '@/app/(dashboard)/agents/types';
import {
  type AppBlockNoteEditor,
  type AppPartialBlock,
  type AppStyledText,
  type AppInlineContent,
} from '@/lib/blocknote/schema';

interface ParseMarkdownOptions {
  editor: AppBlockNoteEditor;
  fullText: string;
  selectedAgent: Agent | null;
  originalStyles?: AppStyledText['styles'];
  greenBlockId?: string;
}

/**
 * Parses markdown text into BlockNote blocks with proper mention handling and styling
 */
export const parseMarkdownToBlocks = async ({
  editor,
  fullText,
  selectedAgent,
  originalStyles = {},
  greenBlockId,
}: ParseMarkdownOptions): Promise<AppPartialBlock[]> => {
  try {
    const sections = fullText.split(/\n\s*\n/);
    const allBlocks: any[] = [];

    for (const section of sections) {
      if (section.trim()) {
        const mdBlocks = await editor.tryParseMarkdownToBlocks(section.trim());
        if (mdBlocks && mdBlocks.length) {
          // Check if first block is a heading and add break above if needed
          if (mdBlocks[0]?.type === 'heading' && allBlocks.length > 0) {
            allBlocks.push({
              type: 'paragraph',
              content: [{ type: 'text', text: '' }],
            });
          }
          allBlocks.push(...mdBlocks);

          // Check if last block is a list item and add break after if needed
          const lastBlock = mdBlocks[mdBlocks.length - 1];
          if (lastBlock?.type === 'bulletListItem' || lastBlock?.type === 'numberedListItem') {
            allBlocks.push({
              type: 'paragraph',
              content: [{ type: 'text', text: '' }],
            });
          }
        }
      } else {
        // Create empty paragraph block for double line breaks
        allBlocks.push({
          type: 'paragraph',
          content: [{ type: 'text', text: '' }],
        });
      }
    }

    if (allBlocks.length > 0 && selectedAgent) {
      // Convert @variable patterns to mention inline content
      const blocksWithMentions = allBlocks.map((block: any) => {
        if (Array.isArray(block.content)) {
          return {
            ...block,
            content: convertMentionsInContent(selectedAgent, block.content),
          };
        }
        return block;
      });

      // Apply original styles to all blocks (but remove diff colors)
      const styledBlocks = blocksWithMentions.map((b: any, idx: number) => {
        if (idx === 0 && greenBlockId) {
          b.id = greenBlockId; // Keep original ID on first block
        }
        if (Array.isArray(b.content)) {
          b.content = b.content.map((c: any) => {
            if (c?.type === 'text') {
              // Remove diff colors (textColor, backgroundColor) but keep other styles
              const { textColor, backgroundColor, ...otherStyles } = originalStyles;
              return {
                ...c,
                styles: {
                  ...otherStyles,
                  ...(c.styles || {}),
                },
              };
            }
            return c;
          });
        }
        return b;
      });

      return styledBlocks;
    }

    return allBlocks;
  } catch (error) {
    console.error('Error parsing markdown:', error);
    throw error;
  }
};

/**
 * Removes diff highlighting (textColor, backgroundColor) from block content.
 * Handles all inline content types: text, mentions, actions, links, etc.
 * Only text content has styles that need cleaning; other types pass through unchanged.
 */
export const cleanupStyling = (content: AppInlineContent[]): AppInlineContent[] => {
  return content.map((item): AppInlineContent => {
    // TODO: Remove this guard after confirming strings never appear in production
    // BlockNote should always return normalized objects, but adding defensive check
    if (typeof item === 'string') {
      console.warn('[cleanupStyling] Unexpected string in content array:', item);
      return { type: 'text', text: item, styles: {} };
    }

    // Only text content has styles to clean up
    if (item.type === 'text') {
      const textItem = item as AppStyledText;
      // TODO: Remove this guard after confirming undefined styles never appear in production
      // BlockNote types require styles on text objects, but adding defensive check
      if (!textItem.styles) {
        console.warn('[cleanupStyling] Unexpected undefined styles on text item:', textItem);
        return { type: 'text', text: textItem.text, styles: {} };
      }
      const { textColor, backgroundColor, ...remainingStyles } = textItem.styles;
      return {
        type: 'text',
        text: textItem.text,
        styles: remainingStyles,
      };
    }
    // Non-text content (mentions, actions, links) passes through unchanged
    return item;
  });
};
