import { MessageRole, OpenAIMessage } from '@/app/(dashboard)/agents/types';

// Normalize raw ticket messages to match simulation display rules.
// - Keep tool calls and tool responses intact
// - Remove assistant-only rows that just repeat the tool name label
// - If assistant message carries tool_calls and its content only equals the tool name, clear content
export const normalizeMessagesForDisplay = (messages: OpenAIMessage[]): OpenAIMessage[] => {
  const norm = (content: OpenAIMessage['content']) => {
    let text = '';
    if (typeof content === 'string') text = content;
    else if (Array.isArray(content)) {
      text = content
        .map((item: any) => (item?.type === 'text' && item.text ? item.text : ''))
        .filter(Boolean)
        .join(' ');
    }
    return text.replace(/\s+/g, ' ').trim().toLowerCase();
  };

  const cleaned: OpenAIMessage[] = [];
  for (let i = 0; i < messages.length; i++) {
    const msg = messages[i] as OpenAIMessage;
    if (msg.role !== MessageRole.ASSISTANT) {
      cleaned.push(msg);
      continue;
    }

    const contentStr = norm(msg.content);
    const hasToolCalls = Array.isArray(msg.tool_calls) && msg.tool_calls.length > 0;
    const thisNames: string[] = hasToolCalls
      ? msg.tool_calls!.map((tc) =>
          String(tc?.function?.name || '')
            .trim()
            .toLowerCase(),
        )
      : [];
    const next = messages[i + 1] as OpenAIMessage | undefined;
    const nextNames: string[] = next?.tool_calls
      ? next.tool_calls.map((tc) =>
          String(tc?.function?.name || '')
            .trim()
            .toLowerCase(),
        )
      : [];

    if (hasToolCalls && contentStr && thisNames.includes(contentStr)) {
      cleaned.push({ ...msg, content: null });
      continue;
    }

    if (!hasToolCalls && contentStr && nextNames.includes(contentStr)) {
      continue; // drop precursor label
    }

    cleaned.push(msg);
  }
  return cleaned;
};
