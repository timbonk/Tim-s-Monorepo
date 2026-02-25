import { Agent } from '@/app/(dashboard)/agents/types';
import { Language } from '@/app/(dashboard)/agents/types';
import { TextContainer } from '@/components/containers/TextContainer';
import { Heading5 } from '@/components/typography/brand';
import { Label } from '@/components/ui/label';
import { Switch } from '@/components/ui/switch';
import { selectedAgentAtom } from '@/jotai/agents';
import { useAtom } from 'jotai';

export const SendSMSConfig = () => {
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);

  if (!selectedAgent) return null;

  const enabled = selectedAgent?.voice_config?.allow_send_sms_tool ?? false;

  const handleEnabledChange = (value: boolean) => {
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        voice_config: {
          ...prevState.voice_config,
          language: prevState.voice_config?.language || ('en-US' as Language),
          min_silence_duration: prevState.voice_config?.min_silence_duration ?? 0.4,
          min_speech_duration_seconds: prevState.voice_config?.min_speech_duration_seconds ?? 0.3,
          sensitivity_threshold: prevState.voice_config?.sensitivity_threshold ?? 0.5,
          allow_keypad_input_tool: prevState.voice_config?.allow_keypad_input_tool ?? false,
          allow_send_sms_tool: value,
          dtmf_config: {
            ...prevState.voice_config?.dtmf_config,
            enabled: value,
            delay_after_press_ms: prevState.voice_config?.dtmf_config?.delay_after_press_ms ?? 500,
          },
        },
      } as Agent;
    });
  };

  return (
    <TextContainer variant="heading-5" isForm={true}>
      <Heading5 isBorder={true} subheader={'Configure your agent to be able to send SMS'}>
        Send SMS configuration
      </Heading5>
      <div className="flex items-center space-x-2">
        <Switch id="send-sms-enabled" checked={enabled} onCheckedChange={handleEnabledChange} />
        <Label htmlFor="transfer-enabled">Enable SMS</Label>
      </div>
    </TextContainer>
  );
};
