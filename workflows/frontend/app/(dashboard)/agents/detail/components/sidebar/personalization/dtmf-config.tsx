import { Label } from '@/components/ui/label';
import { Switch } from '@/components/ui/switch';
import { Slider } from '@/components/ui/slider';
import { useAtom } from 'jotai';
import { selectedAgentAtom } from '@/jotai/agents';
import { Language } from '@/app/(dashboard)/agents/types';
import { TextContainer } from '@/components/containers/TextContainer';
import { BodySmall, Heading5 } from '@/components/typography/brand';
import { Agent } from '@/app/(dashboard)/agents/types';
import { useIsAgentLocked } from '@/app/(dashboard)/agents/hooks/useIsAgentLocked';

export const DTMFConfig = () => {
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const isAgentDisabled = useIsAgentLocked(selectedAgent);

  if (!selectedAgent) return null;

  const enabled = selectedAgent?.voice_config?.dtmf_config?.enabled ?? false;
  const delayMSAfterPress = selectedAgent?.voice_config?.dtmf_config?.delay_after_press_ms;

  const handleEnabledChange = (value: boolean) => {
    if (isAgentDisabled) return;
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
          allow_send_sms_tool: prevState.voice_config?.allow_send_sms_tool ?? false,
          dtmf_config: {
            ...prevState.voice_config?.dtmf_config,
            enabled: value,
            delay_after_press_ms: prevState.voice_config?.dtmf_config?.delay_after_press_ms ?? 500,
          },
        },
      } as Agent;
    });
  };

  const handleDelayChange = (value: number) => {
    if (isAgentDisabled) return;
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
          allow_send_sms_tool: prevState.voice_config?.allow_send_sms_tool ?? false,
          dtmf_config: {
            ...prevState.voice_config?.dtmf_config,
            enabled: prevState.voice_config?.dtmf_config?.enabled ?? false,
            delay_after_press_ms: value,
          },
        },
      } as Agent;
    });
  };

  return (
    <TextContainer variant="heading-5" isForm={true}>
      <Heading5 isBorder={true} subheader={'Enable and configure keypad input handling'}>
        Keypad input configuration
      </Heading5>
      <div className="flex items-center space-x-2">
        <Switch
          id="dtmf-enabled"
          checked={enabled}
          onCheckedChange={handleEnabledChange}
          disabled={isAgentDisabled}
        />
        <Label htmlFor="dtmf-enabled">Enable keypad inputs</Label>
      </div>
      {enabled && (
        <div className="space-y-4">
          <div className="space-y-2">
            <BodySmall>Delay after keypress (ms): {delayMSAfterPress}</BodySmall>
            <Slider
              value={[delayMSAfterPress ?? 100]}
              onValueChange={(value) => handleDelayChange(value[0])}
              min={100}
              max={3000}
              step={100}
              className={isAgentDisabled ? 'cursor-not-allowed' : 'cursor-pointer'}
              disabled={isAgentDisabled}
            />
          </div>
        </div>
      )}
    </TextContainer>
  );
};
