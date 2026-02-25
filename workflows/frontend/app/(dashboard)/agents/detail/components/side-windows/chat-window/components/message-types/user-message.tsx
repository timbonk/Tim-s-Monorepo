import { ImageGrid, isImageArray } from './info-message';
import { ImageInput, OpenAIMessage } from '@/app/(dashboard)/agents/types';
import { openAIMessageContentToString } from '@/app/utils/messages/openAIMessageContentToString';

export const UserMessage = ({ message }: { message: OpenAIMessage }) => {
  if (!message.content) return null;

  const isImage = isImageArray(message.content);

  // Extract text content if not an image
  let displayContent = '';
  if (!isImage) {
    displayContent = openAIMessageContentToString(message.content);
  }

  return (
    <div className="w-full inline-block p-2 rounded-lg bg-background-color text-primary border border-border/60">
      {isImage && <ImageGrid images={message.content as ImageInput[]} />}
      {!isImage && <span className="text-end break-words">{displayContent}</span>}
    </div>
  );
};
