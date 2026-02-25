'use client';

import { useState, useEffect, useCallback } from 'react';
import {
  AgentType,
  RecordingConfig,
  Channel,
  RECORDING_URL_EXPIRY_PRESETS,
  MIN_RECORDING_URL_EXPIRY_SECONDS,
  MAX_RECORDING_URL_EXPIRY_SECONDS,
  TimeUnit,
  SECONDS_PER_MINUTE,
  SECONDS_PER_HOUR,
  SECONDS_PER_DAY,
} from '@/app/(dashboard)/agents/types';
import { selectedChannelAtom, selectedAgentAtom } from '@/jotai/agents';
import { TextContainer } from '@/components/containers/TextContainer';
import { Body, BodySmall, Heading5 } from '@/components/typography/brand';
import { SwitchText } from '@/components/ui/switch-text';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { Input } from '@/components/ui/input';
import { useAtom } from 'jotai';

const PRESET_VALUES = new Set(RECORDING_URL_EXPIRY_PRESETS.map((p) => p.value));

const UNIT_TO_SECONDS: Record<TimeUnit, number> = {
  minutes: SECONDS_PER_MINUTE,
  hours: SECONDS_PER_HOUR,
  days: SECONDS_PER_DAY,
};

const getBestUnit = (seconds: number): { value: number; unit: TimeUnit } => {
  if (seconds % SECONDS_PER_DAY === 0) return { value: seconds / SECONDS_PER_DAY, unit: 'days' };
  if (seconds % SECONDS_PER_HOUR === 0) return { value: seconds / SECONDS_PER_HOUR, unit: 'hours' };
  return { value: Math.round(seconds / SECONDS_PER_MINUTE), unit: 'minutes' };
};

const RecordingConfiguration = () => {
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const [channel] = useAtom(selectedChannelAtom);
  const [customValue, setCustomValue] = useState('');
  const [customUnit, setCustomUnit] = useState<TimeUnit>('hours');
  const [error, setError] = useState('');

  const agentExpiry = selectedAgent?.recording_config?.recording_url_expiry_seconds;
  const currentExpiry = agentExpiry || MIN_RECORDING_URL_EXPIRY_SECONDS;
  const isCustom = !PRESET_VALUES.has(currentExpiry);

  // Sync local input state when agent or its expiry setting changes
  useEffect(() => {
    if (!PRESET_VALUES.has(currentExpiry)) {
      const { value, unit } = getBestUnit(currentExpiry);
      setCustomValue(String(value));
      setCustomUnit(unit);
    } else {
      setCustomValue('');
      setCustomUnit('hours');
    }
    setError('');
  }, [selectedAgent?.id, agentExpiry, currentExpiry]);

  const updateRecordingConfig = useCallback(
    (field: keyof RecordingConfig, value: boolean | number) => {
      setSelectedAgent((prev) => {
        if (!prev) return prev;
        return { ...prev, recording_config: { ...prev.recording_config, [field]: value } };
      });
    },
    [setSelectedAgent],
  );

  if (!selectedAgent) return null;

  const recordingConfig: RecordingConfig = selectedAgent.recording_config || {
    record_audio: false,
    save_chat_history: false,
    redact_pii: false,
  };

  const isVoiceAgent =
    selectedAgent.agent_type === AgentType.VOICE ||
    (selectedAgent.agent_type === AgentType.MULTI_MODAL && channel === Channel.VOICE);

  const isDisabled = !selectedAgent.is_draft;

  const handleSelectChange = (value: string) => {
    setError('');
    if (value === 'custom') {
      const { value: numValue, unit } = getBestUnit(currentExpiry);
      setCustomValue(String(numValue));
      setCustomUnit(unit);
    } else {
      setCustomValue('');
      updateRecordingConfig('recording_url_expiry_seconds', Number(value));
    }
  };

  const validateAndSave = (value = customValue, unit = customUnit) => {
    const numValue = parseFloat(value);
    if (isNaN(numValue) || numValue <= 0) {
      setError('Enter a valid number');
      return;
    }

    const totalSeconds = Math.round(numValue * UNIT_TO_SECONDS[unit]);

    if (totalSeconds < MIN_RECORDING_URL_EXPIRY_SECONDS) {
      setError('Minimum is 1 hour');
      return;
    }

    if (totalSeconds > MAX_RECORDING_URL_EXPIRY_SECONDS) {
      setError('Maximum is 7 days');
      return;
    }

    setError('');
    updateRecordingConfig('recording_url_expiry_seconds', totalSeconds);
  };

  const selectValue = isCustom || customValue ? 'custom' : String(currentExpiry);

  return (
    <TextContainer variant="heading-5" isForm={true}>
      <Heading5 subheader="Configure recording settings for this agent" isBorder={true}>
        Recording Configuration
      </Heading5>

      <div className="flex flex-col gap-6">
        {isVoiceAgent && (
          <div className="space-y-2">
            <Body>Record Audio</Body>
            <BodySmall className="text-gray-500 mt-1">
              Record audio for voice conversations
            </BodySmall>
            <SwitchText
              id="record-audio"
              checked={recordingConfig.record_audio}
              onCheckedChange={(checked) => updateRecordingConfig('record_audio', checked)}
              disabled={isDisabled}
            />
          </div>
        )}

        <div className="space-y-2">
          <Body>Save Chat History</Body>
          <BodySmall className="text-gray-500 mt-1">
            Store conversation history in database
          </BodySmall>
          <SwitchText
            id="save-chat-history"
            checked={recordingConfig.save_chat_history}
            onCheckedChange={(checked) => updateRecordingConfig('save_chat_history', checked)}
            disabled={isDisabled}
          />
        </div>

        <div className="space-y-2">
          <Body>Redact PII</Body>
          <BodySmall className="text-gray-500 mt-1">
            Automatically redact personally identifiable information
          </BodySmall>
          <SwitchText
            id="redact-pii"
            checked={recordingConfig.redact_pii}
            onCheckedChange={(checked) => updateRecordingConfig('redact_pii', checked)}
            disabled={isDisabled}
          />
        </div>

        {isVoiceAgent && (
          <div className="space-y-2">
            <Body>Recording URL Expiry</Body>
            <BodySmall className="text-gray-500 mt-1">
              How long pre-signed URLs for call recordings remain valid
            </BodySmall>
            <Select value={selectValue} onValueChange={handleSelectChange} disabled={isDisabled}>
              <SelectTrigger className="w-full">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {RECORDING_URL_EXPIRY_PRESETS.map((opt) => (
                  <SelectItem key={opt.value} value={String(opt.value)}>
                    {opt.label}
                  </SelectItem>
                ))}
                <SelectItem value="custom">Custom</SelectItem>
              </SelectContent>
            </Select>
            {(isCustom || customValue) && (
              <div className="pt-2 space-y-1">
                <div className="flex items-center gap-2">
                  <Input
                    type="number"
                    min={1}
                    value={customValue}
                    onChange={(e) => setCustomValue(e.target.value)}
                    onBlur={() => validateAndSave()}
                    disabled={isDisabled}
                    className="w-24"
                    placeholder="Value"
                  />
                  <Select
                    value={customUnit}
                    onValueChange={(v) => {
                      const unit = v as TimeUnit;
                      setCustomUnit(unit);
                      validateAndSave(customValue, unit);
                    }}
                    disabled={isDisabled}
                  >
                    <SelectTrigger className="w-28">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="minutes">Minutes</SelectItem>
                      <SelectItem value="hours">Hours</SelectItem>
                      <SelectItem value="days">Days</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                <BodySmall className="text-gray-500">Min: 1 hour, Max: 7 days</BodySmall>
                {error && <BodySmall className="text-red-500">{error}</BodySmall>}
              </div>
            )}
          </div>
        )}
      </div>
    </TextContainer>
  );
};

export default RecordingConfiguration;
