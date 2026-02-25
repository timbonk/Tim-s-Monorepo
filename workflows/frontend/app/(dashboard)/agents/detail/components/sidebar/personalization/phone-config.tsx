import { Slider } from '@/components/ui/slider';
import { useAtom, useAtomValue } from 'jotai';
import { isDevModeAtom, selectedAgentAtom } from '@/jotai/agents';
import { Language, SMSConfig } from '@/app/(dashboard)/agents/types';
import { TextContainer } from '@/components/containers/TextContainer';
import { BodySmall, Heading5 } from '@/components/typography/brand';
import { Agent } from '@/app/(dashboard)/agents/types';
import { SwitchText } from '@/components/ui/switch-text';
import { StackedInputs } from '@/components/inputs/StackedInputs';
import { useIsAgentLocked } from '@/app/(dashboard)/agents/hooks/useIsAgentLocked';

export const PhoneConfig = () => {
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const isAgentDisabled = useIsAgentLocked(selectedAgent);

  const isDevMode = useAtomValue(isDevModeAtom);

  if (!selectedAgent) return null;

  const sms_enabled = selectedAgent?.voice_config?.allow_send_sms_tool ?? false;
  const dtmf_enabled = selectedAgent?.voice_config?.dtmf_config?.enabled ?? false;
  const delayMSAfterPress = selectedAgent?.voice_config?.dtmf_config?.delay_after_press_ms ?? 500;
  const dynamicSpeed = selectedAgent?.voice_config?.dynamic_speed ?? false;
  const dynamicLanguage = selectedAgent?.voice_config?.dynamic_language ?? false;
  const callDurationEnabled = selectedAgent?.voice_config?.call_duration_config?.enabled ?? false;
  const callDurationMinutes =
    selectedAgent?.voice_config?.call_duration_config?.max_duration_minutes ?? 60;
  const transferOnMaxDuration =
    selectedAgent?.voice_config?.call_duration_config?.transfer_on_max_duration ?? false;
  const transferPhoneNumber =
    selectedAgent?.voice_config?.call_duration_config?.transfer_phone_number ?? '';
  const transferEnabled = selectedAgent?.human_transfer_config?.enabled ?? false;

  // SMS Config state
  const smsConfig = selectedAgent.voice_config?.sms_config;
  const smsEnabled = smsConfig?.enabled ?? false;
  const sendOnCallStart = smsConfig?.send_on_call_start ?? false;
  const callStartInstructions = smsConfig?.call_start_sms_instructions ?? '';
  const sendIfUnanswered = smsConfig?.send_if_unanswered ?? false;
  const unansweredInstructions = smsConfig?.unanswered_sms_instructions ?? '';
  const sendIfAnswered = smsConfig?.send_if_answered ?? false;
  const answeredInstructions = smsConfig?.answered_sms_instructions ?? '';

  const handleSMSEnabledChange = (value: boolean) => {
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
            enabled: prevState.voice_config?.dtmf_config?.enabled ?? false,
            delay_after_press_ms: prevState.voice_config?.dtmf_config?.delay_after_press_ms ?? 500,
          },
        },
      } as Agent;
    });
  };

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

  const handleDynamicSpeedChange = (value: boolean) => {
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        voice_config: {
          ...prevState.voice_config,
          dynamic_speed: value,
        },
      } as Agent;
    });
  };

  const handleDynamicLanguageChange = (value: boolean) => {
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        voice_config: {
          ...prevState.voice_config,
          dynamic_language: value,
        },
      } as Agent;
    });
  };

  const handleCallDurationEnabledChange = (value: boolean) => {
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        voice_config: {
          ...prevState.voice_config,
          call_duration_config: {
            ...prevState.voice_config?.call_duration_config,
            enabled: value,
            max_duration_minutes:
              prevState.voice_config?.call_duration_config?.max_duration_minutes ?? 60,
          },
        },
      } as Agent;
    });
  };

  const handleCallDurationMinutesChange = (value: number) => {
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        voice_config: {
          ...prevState.voice_config,
          call_duration_config: {
            ...prevState.voice_config?.call_duration_config,
            enabled: prevState.voice_config?.call_duration_config?.enabled ?? false,
            max_duration_minutes: Math.max(1, Math.min(60, Math.round(value))),
          },
        },
      } as Agent;
    });
  };

  const handleTransferOnMaxDurationChange = (value: boolean) => {
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        voice_config: {
          ...prevState.voice_config,
          call_duration_config: {
            ...prevState.voice_config?.call_duration_config,
            transfer_on_max_duration: value,
          },
        },
      } as Agent;
    });
  };

  const handleTransferPhoneNumberChange = (value: string) => {
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        voice_config: {
          ...prevState.voice_config,
          call_duration_config: {
            ...prevState.voice_config?.call_duration_config,
            transfer_phone_number: value,
          },
        },
      } as Agent;
    });
  };

  const updateSMSConfig = (updates: Partial<SMSConfig>) => {
    setSelectedAgent((prev) => {
      if (!prev) return prev;
      return {
        ...prev,
        voice_config: {
          ...prev.voice_config,
          sms_config: {
            ...(prev.voice_config?.sms_config || {}),
            ...updates,
          },
        },
      } as Agent;
    });
  };

  const handleSMSConfigEnabledChange = (value: boolean) => {
    updateSMSConfig({ enabled: value });
  };

  const handleSendOnCallStartChange = (value: boolean) => {
    updateSMSConfig({ send_on_call_start: value });
  };

  const handleCallStartInstructionsChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    updateSMSConfig({ call_start_sms_instructions: e.target.value });
  };

  const handleSendIfUnansweredChange = (value: boolean) => {
    updateSMSConfig({ send_if_unanswered: value });
  };

  const handleUnansweredInstructionsChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    updateSMSConfig({ unanswered_sms_instructions: e.target.value });
  };

  const handleSendIfAnsweredChange = (value: boolean) => {
    updateSMSConfig({ send_if_answered: value });
  };

  const handleAnsweredInstructionsChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    updateSMSConfig({ answered_sms_instructions: e.target.value });
  };

  return (
    <TextContainer variant="heading-5" isForm={true}>
      <Heading5
        subheader={'Enable and configure phone settings'}
        isPageSectionTab={true}
        isBorder={true}
      >
        Phone configuration
      </Heading5>

      <div className="space-y-4 mt-4">
        <div>
          <SwitchText
            id="send-sms-enabled"
            checked={sms_enabled}
            onCheckedChange={handleSMSEnabledChange}
            label="SMS during calls"
            disabled={isAgentDisabled}
          />
        </div>
        <BodySmall className="text-gray-500">
          When enabled, the agent can send SMS messages to the user during phone calls.
        </BodySmall>
      </div>

      {/* SMS Configuration */}
      <div className="space-y-4">
        <div>
          <SwitchText
            id="sms-config-enabled"
            checked={smsEnabled}
            onCheckedChange={handleSMSConfigEnabledChange}
            label="SMS before and after calls"
            disabled={isAgentDisabled}
          />
        </div>
        <BodySmall className="text-gray-500">
          Configure automated SMS messages to be sent before and after voice calls.
        </BodySmall>
        {smsEnabled && (
          <div className="mt-4 space-y-4">
            {/* Call Start SMS */}
            <div className="border-l-2 border-blue-200 pl-4">
              <SwitchText
                id="sms-call-start"
                checked={sendOnCallStart}
                onCheckedChange={handleSendOnCallStartChange}
                label="Send SMS when call starts"
                disabled={isAgentDisabled}
              />
              <p className="text-xs text-gray-600 mt-1">
                Notify the recipient immediately when an outbound call is initiated
              </p>
              {sendOnCallStart && (
                <textarea
                  className="mt-3 w-full rounded border p-2 text-sm"
                  rows={2}
                  value={callStartInstructions}
                  onChange={handleCallStartInstructionsChange}
                  placeholder="Instructions for call start SMS (e.g., 'We're calling you now regarding your account...')"
                  disabled={isAgentDisabled}
                />
              )}
            </div>

            {/* Unanswered SMS */}
            <div className="border-l-2 border-orange-200 pl-4">
              <SwitchText
                id="sms-unanswered"
                checked={sendIfUnanswered}
                onCheckedChange={handleSendIfUnansweredChange}
                label="Send SMS when call is missed"
                disabled={isAgentDisabled}
              />
              <p className="text-xs text-gray-600 mt-1">
                Send a follow-up SMS when the call goes unanswered or to voicemail
              </p>
              {sendIfUnanswered && (
                <textarea
                  className="mt-3 w-full rounded border p-2 text-sm"
                  rows={2}
                  value={unansweredInstructions}
                  onChange={handleUnansweredInstructionsChange}
                  placeholder="Instructions for missed call SMS (e.g., 'Sorry we missed you. Please call us back...')"
                  disabled={isAgentDisabled}
                />
              )}
            </div>

            {/* Answered SMS */}
            <div className="border-l-2 border-green-200 pl-4">
              <SwitchText
                id="sms-answered"
                checked={sendIfAnswered}
                onCheckedChange={handleSendIfAnsweredChange}
                label="Send SMS when call is completed"
                disabled={isAgentDisabled}
              />
              <p className="text-xs text-gray-600 mt-1">
                Send a thank you SMS after a successful call conversation
              </p>
              {sendIfAnswered && (
                <textarea
                  className="mt-3 w-full rounded border p-2 text-sm"
                  rows={2}
                  value={answeredInstructions}
                  onChange={handleAnsweredInstructionsChange}
                  placeholder="Instructions for post-call SMS (e.g., 'Thank you for speaking with us today...')"
                  disabled={isAgentDisabled}
                />
              )}
            </div>
          </div>
        )}
      </div>

      <div className="space-y-4">
        <div>
          <SwitchText
            id="dtmf-enabled"
            checked={dtmf_enabled}
            onCheckedChange={handleEnabledChange}
            label="IVR Navigation"
            disabled={!isDevMode || isAgentDisabled}
          />
        </div>
        <BodySmall className="text-gray-500">
          When enabled, the agent can press DTMF buttons to navigate IVR systems during phone calls.
          Reach out to the Giga team to {dtmf_enabled ? 'disable' : 'enable'} this feature.
        </BodySmall>

        {isDevMode && (
          <div className={`space-y-2 ${!dtmf_enabled || isAgentDisabled ? 'opacity-50' : ''}`}>
            <BodySmall>
              Delay after keypress (ms): {delayMSAfterPress ? delayMSAfterPress : 100}
            </BodySmall>
            <Slider
              value={[delayMSAfterPress ?? 100]}
              onValueChange={(value) => {
                if (isAgentDisabled) return;
                handleDelayChange(value[0]);
              }}
              min={100}
              max={3000}
              step={100}
              className={dtmf_enabled && !isAgentDisabled ? 'cursor-pointer' : 'cursor-not-allowed'}
              disabled={!dtmf_enabled || isAgentDisabled}
            />
            <div className="flex justify-between text-xs text-gray-500">
              <span>100ms</span>
              <span>3000ms</span>
            </div>
          </div>
        )}
      </div>

      {/* Dynamic Features (Dev Mode Only) */}
      {isDevMode && (
        <>
          {/* Max Call Duration */}
          <div className="space-y-4">
            <div>
              <SwitchText
                id="max-call-duration-enabled"
                checked={callDurationEnabled}
                onCheckedChange={handleCallDurationEnabledChange}
                label="Max Call Duration"
                disabled={isAgentDisabled}
              />
            </div>
            <BodySmall className="text-gray-500">
              When enabled, the agent will automatically end or transfer the call after the
              configured number of minutes.
            </BodySmall>

            {/* Transfer on Max Duration - moved above duration slider */}
            <div
              className={`pl-4 border-l-2 border-gray-200 space-y-3 ${!callDurationEnabled ? 'opacity-50' : ''}`}
            >
              <SwitchText
                id="transfer-on-max-duration"
                label="Transfer When Duration Exceeded"
                checked={transferOnMaxDuration}
                onCheckedChange={handleTransferOnMaxDurationChange}
                disabled={isAgentDisabled || !callDurationEnabled}
              />

              {transferOnMaxDuration && (
                <div>
                  <StackedInputs
                    items={[{ primaryValue: transferPhoneNumber }]}
                    onItemChange={(index, field, value) => {
                      handleTransferPhoneNumberChange(value as string);
                    }}
                    onItemRemove={() => {}}
                    onItemAdd={null}
                    primaryLabel="Transfer Phone Number"
                    primaryPlaceholder="+1234567890"
                    primaryInputType="text"
                    secondaryInputType="none"
                    hideAddButton={true}
                    hideRemoveButton={true}
                    disabled={isAgentDisabled || !callDurationEnabled}
                  />
                </div>
              )}
            </div>

            <div className={`space-y-2 ${!callDurationEnabled ? 'opacity-50' : ''}`}>
              <BodySmall>Duration (minutes): {callDurationMinutes}</BodySmall>
              <Slider
                value={[callDurationMinutes]}
                onValueChange={(value) => handleCallDurationMinutesChange(value[0])}
                min={1}
                max={60}
                step={1}
                className={
                  callDurationEnabled && !isAgentDisabled ? 'cursor-pointer' : 'cursor-not-allowed'
                }
                disabled={!callDurationEnabled || isAgentDisabled}
              />
              <div className="flex justify-between text-xs text-gray-500">
                <span>1m</span>
                <span>60m</span>
              </div>
            </div>
          </div>

          <div className="space-y-4">
            <div>
              <SwitchText
                id="dynamic-speed-enabled"
                checked={dynamicSpeed}
                onCheckedChange={handleDynamicSpeedChange}
                label="Dynamic Speed"
                disabled={isAgentDisabled}
              />
            </div>
            <BodySmall className="text-gray-500">
              When enabled, the agent can dynamically adjust speech speed based on context and user
              preferences.
            </BodySmall>
          </div>

          <div className="space-y-4">
            <div>
              <SwitchText
                id="dynamic-language-enabled"
                checked={dynamicLanguage}
                onCheckedChange={handleDynamicLanguageChange}
                label="Dynamic Language"
                disabled={isAgentDisabled}
              />
            </div>
            <BodySmall className="text-gray-500">
              When enabled, the agent can dynamically switch languages based on user input and
              context.
            </BodySmall>
          </div>
        </>
      )}
    </TextContainer>
  );
};
