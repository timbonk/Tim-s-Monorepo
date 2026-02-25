/**
 * Markdown to BlockNote Conversion Utilities
 *
 * These functions convert between markdown text patterns and BlockNote inline content.
 * They are separated from the schema definitions to allow testing without BlockNote imports.
 */

interface TextContent {
  type: 'text';
  text: string;
  styles?: Record<string, unknown>;
}

interface MentionContent {
  type: 'mention';
  props: { mention: string };
}

interface ActionContent {
  type: 'action';
  props: { actionName: string };
}

type InlineContentItem = TextContent | MentionContent | ActionContent | unknown;

interface BlockWithContent {
  id?: string;
  type: string;
  props?: Record<string, unknown>;
  content?: InlineContentItem[] | unknown; // Can be array (paragraph) or table content
  children?: BlockWithContent[];
}

/**
 * Convert {@variableName} patterns in text to mention inline content
 * Used when parsing markdown into BlockNote blocks
 *
 * Code-styled text that is entirely a single {@mention} pattern is still
 * converted — the backticks in markdown are just used for visual emphasis.
 * Code-styled text with mixed content is kept as-is.
 */
export const convertMentionsInContent = (
  content: InlineContentItem[],
  availableMentions?: string[],
): InlineContentItem[] => {
  if (!Array.isArray(content)) return content;

  const newContent: InlineContentItem[] = [];

  for (const item of content) {
    const typedItem = item as {
      type?: string;
      text?: string;
      styles?: Record<string, unknown>;
    };

    // Code-styled text: only convert if the entire text is a single {@mention}
    if (typedItem?.styles?.code) {
      if (typedItem?.type === 'text' && typeof typedItem.text === 'string') {
        const exactMatch = typedItem.text.match(/^\{@([a-zA-Z_][a-zA-Z0-9_]*)\}$/);
        if (exactMatch) {
          const mentionName = exactMatch[1];
          if (!availableMentions || availableMentions.includes(mentionName)) {
            newContent.push({ type: 'mention', props: { mention: mentionName } });
            continue;
          }
        }
      }
      newContent.push(item);
      continue;
    }

    if (typedItem?.type === 'text' && typeof typedItem.text === 'string') {
      const text = typedItem.text;
      // Match {@variableName} pattern
      const mentionRegex = /\{@([a-zA-Z_][a-zA-Z0-9_]*)\}/g;
      let lastIndex = 0;
      let match;

      while ((match = mentionRegex.exec(text)) !== null) {
        // Add text before the mention
        if (match.index > lastIndex) {
          newContent.push({
            type: 'text',
            text: text.slice(lastIndex, match.index),
            styles: typedItem.styles || {},
          });
        }

        const mentionName = match[1]; // Variable name without {@}

        // If availableMentions is provided, check against it; otherwise accept all
        if (!availableMentions || availableMentions.includes(mentionName)) {
          // Convert to mention inline content
          newContent.push({
            type: 'mention',
            props: { mention: mentionName },
          });
        } else {
          // Keep as plain text if not in the allowed list
          newContent.push({
            type: 'text',
            text: match[0], // Include the full {@name}
            styles: typedItem.styles || {},
          });
        }

        lastIndex = match.index + match[0].length;
      }

      // Add remaining text after last match
      if (lastIndex < text.length) {
        newContent.push({
          type: 'text',
          text: text.slice(lastIndex),
          styles: typedItem.styles || {},
        });
      } else if (lastIndex === 0) {
        // No matches, keep original
        newContent.push(item);
      }
    } else {
      newContent.push(item);
    }
  }

  return newContent;
};

/**
 * Convert {actionName()} patterns in text to action inline content
 *
 * Code-styled text that is entirely a single {action()} pattern is still
 * converted — the backticks in markdown are just used for visual emphasis.
 * Code-styled text with mixed content is kept as-is.
 */
export const convertActionsInContent = (
  content: InlineContentItem[],
  availableActions?: string[],
): InlineContentItem[] => {
  if (!Array.isArray(content)) return content;

  const newContent: InlineContentItem[] = [];

  for (const item of content) {
    const typedItem = item as {
      type?: string;
      text?: string;
      styles?: Record<string, unknown>;
    };

    // Code-styled text: only convert if the entire text is a single {action()}
    if (typedItem?.styles?.code) {
      if (typedItem?.type === 'text' && typeof typedItem.text === 'string') {
        const exactMatch = typedItem.text.match(/^\{([a-zA-Z_][a-zA-Z0-9_]*)\(\)\}$/);
        if (exactMatch) {
          const actionName = exactMatch[1];
          if (!availableActions || availableActions.includes(actionName)) {
            newContent.push({ type: 'action', props: { actionName } });
            continue;
          }
        }
      }
      newContent.push(item);
      continue;
    }

    if (typedItem?.type === 'text' && typeof typedItem.text === 'string') {
      const text = typedItem.text;
      // Match {actionName()} pattern - braces with empty parentheses
      const actionRegex = /\{([a-zA-Z_][a-zA-Z0-9_]*)\(\)\}/g;
      let lastIndex = 0;
      let match;

      while ((match = actionRegex.exec(text)) !== null) {
        if (match.index > lastIndex) {
          newContent.push({
            type: 'text',
            text: text.slice(lastIndex, match.index),
            styles: typedItem.styles || {},
          });
        }

        const actionName = match[1];

        // If availableActions is provided, check against it; otherwise accept all
        if (!availableActions || availableActions.includes(actionName)) {
          newContent.push({
            type: 'action',
            props: { actionName },
          });
        } else {
          newContent.push({
            type: 'text',
            text: match[0],
            styles: typedItem.styles || {},
          });
        }

        lastIndex = match.index + match[0].length;
      }

      if (lastIndex < text.length) {
        newContent.push({
          type: 'text',
          text: text.slice(lastIndex),
          styles: typedItem.styles || {},
        });
      } else if (lastIndex === 0) {
        // No matches, keep original
        newContent.push(item);
      }
    } else {
      newContent.push(item);
    }
  }

  return newContent;
};

interface ProcessBlocksWithCustomInlineContentArgsIface {
  blocks: BlockWithContent[];
  availableMentions?: string[];
  availableActions?: string[];
}

/**
 * Process blocks to convert {@mentions} and {actions()} from markdown text.
 *
 * IMPORTANT: Code blocks are NOT processed - their content is literal code
 * and should not have {@mentions} or {actions()} converted.
 */
export const processBlocksWithCustomInlineContent = (
  args: ProcessBlocksWithCustomInlineContentArgsIface,
): BlockWithContent[] => {
  const { blocks, availableMentions, availableActions } = args;
  return blocks.map((block) => {
    const processed = { ...block };

    // Skip code blocks - their content is literal code
    if (block.type === 'codeBlock') {
      return processed;
    }

    // Process content array for inline content
    if (Array.isArray(block.content)) {
      let content = convertMentionsInContent(block.content, availableMentions);
      content = convertActionsInContent(content, availableActions);
      processed.content = content;
    }

    // Recursively process children
    if (Array.isArray(block.children) && block.children.length > 0) {
      processed.children = processBlocksWithCustomInlineContent({
        blocks: block.children,
        availableMentions,
        availableActions,
      });
    }

    return processed;
  });
};

/**
 * Process blocks to convert "// " prefixed paragraphs to comment blocks.
 * This is the inverse of the CommentBlockSpec.toExternalHTML which renders
 * comment blocks with "// " prefix.
 */
export const processCommentBlocks = (blocks: BlockWithContent[]): BlockWithContent[] =>
  blocks.map((block) => {
    // Check if this is a paragraph that starts with "// "
    if (block.type === 'paragraph' && Array.isArray(block.content)) {
      const firstItem = block.content[0] as TextContent;

      if (firstItem?.type === 'text' && firstItem.text?.startsWith('// ')) {
        // Convert to comment block and strip the "// " prefix
        const newContent = [...block.content];
        const strippedText = firstItem.text.slice(3); // Remove "// "

        if (strippedText) {
          newContent[0] = { ...firstItem, text: strippedText };
        } else {
          // The "// " was the entire first text node, remove it
          newContent.shift();
        }

        return {
          id: block.id,
          type: 'comment',
          props: {},
          content: newContent,
          children: block.children ? processCommentBlocks(block.children) : [],
        };
      }

      // Also handle "//" with no content after (empty comment)
      if (firstItem?.type === 'text' && firstItem.text === '//') {
        return {
          id: block.id,
          type: 'comment',
          props: {},
          content: [],
          children: block.children ? processCommentBlocks(block.children) : [],
        };
      }
    }

    // Not a comment paragraph - keep as-is but check children for nested comments
    return {
      ...block,
      children: block.children ? processCommentBlocks(block.children) : block.children,
    };
  });
