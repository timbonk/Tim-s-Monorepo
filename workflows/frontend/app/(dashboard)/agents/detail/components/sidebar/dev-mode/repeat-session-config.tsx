'use client';

import { useAtom } from 'jotai';
import { selectedAgentAtom } from '@/jotai/agents';
import { SwitchText } from '@/components/ui/switch-text';
import { BodySmall, Heading5 } from '@/components/typography/brand';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Button } from '@/components/ui/button';
import { X } from 'lucide-react';
import { useState } from 'react';
import { TextContainer } from '@/components/containers/TextContainer';

const RepeatSessionConfiguration = () => {
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const [newField, setNewField] = useState('');

  // Early return if no agent is selected
  if (!selectedAgent) return null;

  const repeatSessionConfig = selectedAgent.repeat_session_config ?? {
    enabled: false,
    lookback_minutes: 30,
    fields_to_match: ['from_number'],
  };

  const handleEnabledChange = (value: boolean) => {
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        repeat_session_config: {
          enabled: value,
          lookback_minutes: prevState.repeat_session_config?.lookback_minutes ?? 30,
          fields_to_match: prevState.repeat_session_config?.fields_to_match ?? ['from_number'],
        },
      };
    });
  };

  const handleLookbackMinutesChange = (value: string) => {
    const numValue = parseInt(value);
    if (isNaN(numValue) || numValue < 1) return;

    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        repeat_session_config: {
          enabled: prevState.repeat_session_config?.enabled ?? false,
          lookback_minutes: numValue,
          fields_to_match: prevState.repeat_session_config?.fields_to_match ?? ['from_number'],
        },
      };
    });
  };

  const handleAddField = () => {
    if (!newField.trim()) return;

    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        repeat_session_config: {
          enabled: prevState.repeat_session_config?.enabled ?? false,
          lookback_minutes: prevState.repeat_session_config?.lookback_minutes ?? 30,
          fields_to_match: [
            ...(prevState.repeat_session_config?.fields_to_match ?? []),
            newField.trim(),
          ],
        },
      };
    });
    setNewField('');
  };

  const handleRemoveField = (index: number) => {
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      const updatedFields = [...(prevState.repeat_session_config?.fields_to_match ?? [])];
      updatedFields.splice(index, 1);
      return {
        ...prevState,
        repeat_session_config: {
          enabled: prevState.repeat_session_config?.enabled ?? false,
          lookback_minutes: prevState.repeat_session_config?.lookback_minutes ?? 30,
          fields_to_match: updatedFields,
        },
      };
    });
  };

  return (
    <TextContainer variant="heading-5" isForm={true}>
      <Heading5
        subheader="Configure how the agent identifies and handles repeat sessions from the same user"
        isBorder={true}
      >
        Repeat Session Configuration
      </Heading5>

      <div className="flex flex-col gap-6">
        <div className="space-y-2">
          <SwitchText
            id="repeat-session-enabled"
            checked={repeatSessionConfig.enabled}
            onCheckedChange={handleEnabledChange}
            label="Enable Repeat Session Detection"
            disabled={!selectedAgent.is_draft}
          />
          <BodySmall className="text-gray-500 mt-1">
            When enabled, the agent will identify repeat sessions from the same user within the
            lookback period.
          </BodySmall>
        </div>

        {repeatSessionConfig.enabled && (
          <div className="space-y-4">
            <div>
              <Label htmlFor="lookback-minutes">Lookback Period (minutes)</Label>
              <Input
                id="lookback-minutes"
                type="number"
                min="1"
                value={repeatSessionConfig.lookback_minutes}
                onChange={(e) => handleLookbackMinutesChange(e.target.value)}
                disabled={!selectedAgent.is_draft}
                className="mt-1"
              />
              <BodySmall className="text-gray-500 mt-1">
                How far back to look for previous sessions from the same user.
              </BodySmall>
            </div>

            <div>
              <Label>Fields to Match</Label>
              <BodySmall className="text-gray-500 mb-2">
                Fields to use when identifying if a session is a repeat from the same user.
              </BodySmall>
              <div className="space-y-2">
                {repeatSessionConfig.fields_to_match.map((field, index) => (
                  <div key={index} className="flex items-center gap-2">
                    <span className="text-sm bg-gray-100 text-black px-2 py-1 rounded">
                      {field}
                    </span>
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      onClick={() => handleRemoveField(index)}
                      disabled={!selectedAgent.is_draft}
                    >
                      <X className="h-4 w-4" />
                    </Button>
                  </div>
                ))}
                <div className="flex gap-2 items-center">
                  <Input
                    placeholder="Add field (e.g., from_number, user_id)"
                    value={newField}
                    onChange={(e) => setNewField(e.target.value)}
                    disabled={!selectedAgent.is_draft}
                    onKeyPress={(e) => {
                      if (e.key === 'Enter') {
                        e.preventDefault();
                        handleAddField();
                      }
                    }}
                  />
                  <Button
                    type="button"
                    variant="outline"
                    onClick={handleAddField}
                    disabled={!selectedAgent.is_draft || !newField.trim()}
                  >
                    Add
                  </Button>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </TextContainer>
  );
};

export default RepeatSessionConfiguration;
