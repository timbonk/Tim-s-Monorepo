import { OpenAIMessage } from '@/app/(dashboard)/agents/types';
import { openAIMessageContentToString } from '@/app/utils/messages/openAIMessageContentToString';

export const StatusMessage = ({
  message,
  title,
  icon,
}: {
  message: OpenAIMessage;
  title: string;
  icon: React.ReactNode;
}) => {
  const displayContent = openAIMessageContentToString(message.content);

  return (
    <div className="flex items-center p-3 mb-2 w-full text-sm text-primary bg-background-secondary border border-border/60 rounded">
      <div className="flex items-center gap-2 min-w-[130px]">
        {icon}
        <span className="font-bold">{title}:</span>
      </div>

      <span className="text-start w-full ml-2 whitespace-pre-line">{displayContent}</span>
    </div>
  );
};
