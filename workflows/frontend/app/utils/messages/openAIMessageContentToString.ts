import { OpenAIMessage } from '@/app/(dashboard)/agents/types';

export const openAIMessageContentToString = (content: OpenAIMessage['content']): string => {
  if (!content) return '';

  // Handle string content
  if (typeof content === 'string') {
    return content;
  }
  // Handle array of content items
  else if (Array.isArray(content) && content.length > 0) {
    // Extract text from content items
    return content
      .filter((item) => item.type === 'text')
      .map((item) => (item as { text: string }).text)
      .join('\n');
  }

  return '';
};
