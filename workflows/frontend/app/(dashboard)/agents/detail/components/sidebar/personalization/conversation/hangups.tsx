import { useState, useEffect } from 'react';
import { useAtom } from 'jotai';
import { selectedAgentAtom } from '@/jotai/agents';
import { BodySmall } from '@/components/typography/brand';
import { StackedInputs } from '@/components/inputs/StackedInputs';
import { AgentType, CloseReason } from '@/app/(dashboard)/agents/types';
import { SwitchText } from '@/components/ui/switch-text';
import { useIsAgentLocked } from '@/app/(dashboard)/agents/hooks/useIsAgentLocked';

export const Hangups = () => {
  const [endConversationReasons, setEndConversationReasons] = useState<CloseReason[]>([]);
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const isAgentDisabled = useIsAgentLocked(selectedAgent);

  const endConversationEnabled = selectedAgent?.close_ticket_config?.enabled ?? false;
  const closeReasons = selectedAgent?.close_ticket_config?.close_reasons ?? [];

  useEffect(() => {
    setEndConversationReasons(
      closeReasons.length > 0 ? closeReasons : [{ name: '', description: '' }],
    );
  }, [closeReasons]);

  const handleEndConversationEnabledChange = (value: boolean) => {
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        close_ticket_config: {
          ...prevState.close_ticket_config,
          enabled: value,
        },
      };
    });
  };

  const handleEndConversationReasonChange = (
    index: number,
    field: keyof CloseReason,
    value: string,
  ) => {
    const updatedReasons = [...endConversationReasons];
    updatedReasons[index] = { ...updatedReasons[index], [field]: value };
    setEndConversationReasons(updatedReasons);

    const nonEmptyReasons = updatedReasons.filter(
      (reason) => reason.name.trim() !== '' || reason.description.trim() !== '',
    );

    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        close_ticket_config: {
          ...prevState.close_ticket_config,
          close_reasons: nonEmptyReasons,
        },
      };
    });
  };

  const handleAddEndConversationReason = () => {
    if (
      endConversationReasons.some((reason) => !reason.name.trim() && !reason.description.trim())
    ) {
      return;
    }
    const updatedReasons = [...endConversationReasons, { name: '', description: '' }];
    setEndConversationReasons(updatedReasons);
  };

  const handleRemoveEndConversationReason = (index: number) => {
    if (endConversationReasons.length > 1) {
      const updatedReasons = endConversationReasons.filter((_, i) => i !== index);
      setEndConversationReasons(updatedReasons);

      const nonEmptyReasons = updatedReasons.filter(
        (reason) => reason.name.trim() !== '' || reason.description.trim() !== '',
      );

      setSelectedAgent((prevState) => {
        if (!prevState) return prevState;
        return {
          ...prevState,
          close_ticket_config: {
            ...prevState.close_ticket_config,
            close_reasons: nonEmptyReasons,
          },
        };
      });
    } else {
      setEndConversationReasons([{ name: '', description: '' }]);

      setSelectedAgent((prevState) => {
        if (!prevState) return prevState;
        return {
          ...prevState,
          close_ticket_config: {
            ...prevState.close_ticket_config,
            close_reasons: [],
          },
        };
      });
    }
  };

  return (
    <div>
      <div className="flex items-center space-x-2">
        <SwitchText
          id="close-ticket-enabled"
          checked={endConversationEnabled}
          onCheckedChange={handleEndConversationEnabledChange}
          disabled={isAgentDisabled}
        />
      </div>
      <BodySmall className="text-gray-500 mt-4" isSecondary={isAgentDisabled}>
        When enabled, the agent can end the{' '}
        {selectedAgent?.agent_type === AgentType.VOICE ? 'call' : 'chat'}.
      </BodySmall>
      <div className="space-y-4 mt-6">
        <StackedInputs
          items={endConversationReasons.map((reason) => ({
            primaryValue: reason.description,
            secondaryValue: reason.name,
          }))}
          onItemChange={(index, field, value) => {
            const mappedField = field === 'primaryValue' ? 'description' : 'name';
            handleEndConversationReasonChange(
              index,
              mappedField as keyof CloseReason,
              value as string,
            );
          }}
          onItemRemove={handleRemoveEndConversationReason}
          onItemAdd={handleAddEndConversationReason}
          primaryLabel="Agent should hangup when..."
          secondaryLabel="Internal tag"
          primaryPlaceholder="E.g. The customer's issue has been resolved"
          secondaryPlaceholder="E.g. Issue resolved"
          primaryWidth="flex-1"
          secondaryWidth="w-[30%]"
          primaryFieldName="primaryValue"
          secondaryFieldName="secondaryValue"
          disableAddButton={endConversationReasons.some(
            (reason) => !reason.name.trim() && !reason.description.trim(),
          )}
          disableFirstRemoveButton={false}
          disabled={!endConversationEnabled || isAgentDisabled}
        />
      </div>
    </div>
  );
};
