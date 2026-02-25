import { TextContainer } from '@/components/containers/TextContainer';
import { Heading5 } from '@/components/typography/brand';
import { SwitchText } from '@/components/ui/switch-text';
import { useAtom } from 'jotai';
import { selectedAgentAtom } from '@/jotai/agents';
import { Agent, VoicemailConfig } from '@/app/(dashboard)/agents/types';
import { cn } from '@/lib/utils';
import { useIsAgentLocked } from '@/app/(dashboard)/agents/hooks/useIsAgentLocked';

export const VoicemailConfigComponent = () => {
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const isAgentDisabled = useIsAgentLocked(selectedAgent);

  if (!selectedAgent) return null;

  const enabled = selectedAgent.voice_config?.voicemail_config?.enabled ?? false;
  const instructions = selectedAgent.voice_config?.voicemail_config?.instructions ?? '';

  const handleEnabledChange = (value: boolean) => {
    setSelectedAgent((prev) => {
      if (!prev) return prev;
      return {
        ...prev,
        voice_config: {
          ...prev.voice_config,
          voicemail_config: {
            ...(prev.voice_config?.voicemail_config as VoicemailConfig),
            enabled: value,
          },
        },
      } as Agent;
    });
  };

  const handleInstructionsChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    const val = e.target.value;
    setSelectedAgent((prev) => {
      if (!prev) return prev;
      return {
        ...prev,
        voice_config: {
          ...prev.voice_config,
          voicemail_config: {
            ...(prev.voice_config?.voicemail_config as VoicemailConfig),
            instructions: val,
          },
        },
      } as Agent;
    });
  };

  return (
    <TextContainer variant="heading-5" isForm>
      <Heading5
        isBorder={true}
        subheader="Enable voicemail so the agent can leave a message when the user is unavailable."
      >
        Voicemail configuration
      </Heading5>
      <div className="mt-4">
        <SwitchText
          id="voicemail-enabled"
          checked={enabled}
          onCheckedChange={handleEnabledChange}
          label="Voicemail enabled"
          disabled={isAgentDisabled}
        />
        {enabled && (
          <textarea
            className={cn(
              'mt-3 w-full rounded border p-2 text-sm',
              isAgentDisabled ? 'text-secondary' : 'text-foreground',
            )}
            rows={3}
            value={instructions}
            onChange={handleInstructionsChange}
            placeholder="Voicemail instructions for the AI agent"
            disabled={isAgentDisabled}
          />
        )}
      </div>
    </TextContainer>
  );
};
