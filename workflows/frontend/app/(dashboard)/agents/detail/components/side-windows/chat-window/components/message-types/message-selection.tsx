import { ConversationState } from '@/app/(dashboard)/agents/types';
import { RootState } from '@/app/state';
import { setConversationState } from '@/app/state/playgroundSlice';
import { Button } from '@/components/ui/button';
import { useSelector } from 'react-redux';
import { useDispatch } from 'react-redux';

interface MessageSelectionProps {
  sendMessage: (messageContent: string | string[]) => void;
}

export const MessageSelection = ({ sendMessage }: MessageSelectionProps) => {
  const options = ['Stale/Rotten', 'Expired', 'Crushed/Broken', 'Other'];

  const dispatch = useDispatch();
  const conversationState = useSelector((state: RootState) => state.agents.conversation_state);

  function handleOptionClick(option: string) {
    sendMessage(option);
    dispatch(setConversationState({ state: ConversationState.CHAT_ENDED }));
  }

  return (
    <>
      {/* Options */}
      {conversationState === ConversationState.CHAT_STARTED && (
        <div className="flex flex-col gap-2">
          {options.map((option) => (
            <Button
              key={option}
              onClick={() => handleOptionClick(option)}
              variant="outline"
              className="text-left w-full"
            >
              {option}
            </Button>
          ))}
        </div>
      )}
    </>
  );
};
