import { BeginConversationType } from '@/app/(dashboard)/agents/types';
import { BodySmall } from '@/components/typography/brand';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { selectedAgentAtom } from '@/jotai/agents';
import { useAtom } from 'jotai';
import { useIsAgentLocked } from '@/app/(dashboard)/agents/hooks/useIsAgentLocked';

export const InitialSpeaker = () => {
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const isAgentDisabled = useIsAgentLocked(selectedAgent);

  const handleInitialSpeakerChange = (value: BeginConversationType) => {
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        initial_speaker: value,
      };
    });
  };

  return (
    <div className="space-y-1">
      <BodySmall isSecondary={isAgentDisabled}>Who speaks first</BodySmall>
      <Select
        value={selectedAgent?.initial_speaker}
        onValueChange={(value) => handleInitialSpeakerChange(value as BeginConversationType)}
        disabled={isAgentDisabled}
      >
        <SelectTrigger className="rounded-full bg-background-secondary">
          <SelectValue placeholder="Select who speaks first" />
        </SelectTrigger>
        <SelectContent>
          <SelectItem value={BeginConversationType.HUMAN_FIRST}>Human first</SelectItem>
          <SelectItem value={BeginConversationType.AI_FIRST}>AI first</SelectItem>
        </SelectContent>
      </Select>
    </div>
  );
};
