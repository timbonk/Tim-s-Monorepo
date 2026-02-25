import { OpenAIMessage } from '@/app/(dashboard)/agents/types';
import { openAIMessageContentToString } from '@/app/utils/messages/openAIMessageContentToString';

export const AssistantMessage = ({ message }: { message: OpenAIMessage }) => {
  if (!message.content) return null;

  const displayContent = openAIMessageContentToString(message.content);

  return (
    <div className="w-full inline-block p-2 rounded-lg bg-background-secondary text-primary border border-border/60">
      <span className="text-end break-words">{displayContent}</span>
    </div>
  );
};
