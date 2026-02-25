import { Agent } from '@/app/(dashboard)/agents/types';
import { getVariableStoreKeys } from '@/lib/blocknote/schema';

// Helper function to convert @variable patterns to mention inline content
export const convertMentionsInContent = (agent: Agent, content: any[]): any[] => {
  if (!Array.isArray(content)) return content;

  // Get the available mention list
  const availableMentions = getVariableStoreKeys(agent);

  const newContent: any[] = [];

  for (const item of content) {
    if (item?.type === 'text' && typeof item.text === 'string') {
      const text = item.text;
      const mentionRegex = /@([a-zA-Z_][a-zA-Z0-9_]*)/g;
      let lastIndex = 0;
      let match;

      while ((match = mentionRegex.exec(text)) !== null) {
        // Add text before the mention
        if (match.index > lastIndex) {
          newContent.push({
            type: 'text',
            text: text.slice(lastIndex, match.index),
            styles: item.styles || {},
          });
        }

        const mentionName = match[1]; // The variable name without @

        // Check if this mention exists in the available mentions list
        if (availableMentions.includes(mentionName)) {
          // Add the mention as inline content
          newContent.push({
            type: 'mention',
            props: {
              mention: mentionName,
            },
          });
        } else {
          // Keep as plain text if not in the mention list
          newContent.push({
            type: 'text',
            text: match[0], // Include the @ symbol
            styles: item.styles || {},
          });
        }

        lastIndex = match.index + match[0].length;
      }

      // Add remaining text after the last mention
      if (lastIndex < text.length) {
        newContent.push({
          type: 'text',
          text: text.slice(lastIndex),
          styles: item.styles || {},
        });
      }
    } else {
      // If it's not text or doesn't contain mentions, keep as is
      newContent.push(item);
    }
  }

  return newContent;
};
