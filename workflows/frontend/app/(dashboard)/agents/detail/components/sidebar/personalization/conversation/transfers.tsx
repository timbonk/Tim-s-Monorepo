import { useState, useEffect, useRef } from 'react';
import { useAtom, useAtomValue } from 'jotai';
import { selectedAgentAtom, selectedChannelAtom } from '@/jotai/agents';
import { BodySmall } from '@/components/typography/brand';
import { Checkbox } from '@/components/ui/checkbox';
import { StackedInputs } from '@/components/inputs/StackedInputs';
import { Textarea } from '@/components/ui/textarea';
import { cn } from '@/lib/utils';
import { Agent, AgentType, TransferReason, Channel } from '@/app/(dashboard)/agents/types';
import {
  DEFAULT_TRANFER_REASON,
  DEFAULT_CUSTOM_TRANSFER_CODE_TEMPLATE,
} from '@/app/(dashboard)/agents/constants';
import { SwitchText } from '@/components/ui/switch-text';
import { useIsUserInGiga } from '@/hooks/auth/useIsGigaEmployee';
import { useIsAgentLocked } from '@/app/(dashboard)/agents/hooks/useIsAgentLocked';
import CodeEditor from '@/components/inputs/CodeEditor';
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from '@/components/ui/accordion';
import { Code } from 'lucide-react';

enum TransferFieldNames {
  DESCRIPTION = 'description',
  NAME = 'name',
  PHONE_NUMBER = 'phone_number',
  IVR_INPUT = 'ivr_input',
}

export const Transfers = () => {
  const [currentTransferReasons, setCurrentTransferReasons] = useState<TransferReason[]>([]);
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const isAgentDisabled = useIsAgentLocked(selectedAgent);

  const inputRefs = useRef<(HTMLInputElement | null)[]>([]);

  const transferEnabled = selectedAgent?.human_transfer_config?.enabled ?? false;
  const shouldTransferUsingSipRefer = selectedAgent?.voice_config?.should_transfer_using_sip_refer;
  const channel = useAtomValue(selectedChannelAtom);
  const isVoiceAgent =
    selectedAgent?.agent_type === AgentType.VOICE ||
    (selectedAgent?.agent_type === AgentType.MULTI_MODAL && channel === Channel.VOICE);
  const transferReasons = selectedAgent?.human_transfer_config?.transfer_reasons ?? [];
  const isUserInGiga = useIsUserInGiga();
  const enableIVRInput =
    (selectedAgent?.human_transfer_config?.enable_ivr_input ?? false) && isUserInGiga;
  const customTransferCodeEnabled =
    selectedAgent?.human_transfer_config?.custom_transfer_code?.enabled ?? false;
  const customTransferCode = selectedAgent?.human_transfer_config?.custom_transfer_code?.code ?? '';

  useEffect(() => {
    setCurrentTransferReasons(
      transferReasons.length > 0 ? transferReasons : [DEFAULT_TRANFER_REASON],
    );
  }, [transferReasons]);

  const handleTransferReasonChange = (
    index: number,
    field: keyof TransferReason,
    value: string,
  ) => {
    const updatedReasons = [...currentTransferReasons];

    updatedReasons[index] = { ...updatedReasons[index], [field]: value };

    setCurrentTransferReasons(updatedReasons);

    // Update the agent directly
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        human_transfer_config: {
          ...prevState.human_transfer_config,
          transfer_reasons: updatedReasons,
        },
      };
    });
  };

  const handleAddTransferReason = () => {
    if (
      currentTransferReasons.some(
        (reason) => reason.name.trim() === '' && reason.description.trim() === '',
      )
    ) {
      return;
    }
    const updatedReasons = [...currentTransferReasons, DEFAULT_TRANFER_REASON];
    setCurrentTransferReasons(updatedReasons);
  };

  const handleRemoveTransferReason = (index: number) => {
    if (currentTransferReasons.length > 1) {
      const updatedReasons = currentTransferReasons.filter((_, i) => i !== index);
      setCurrentTransferReasons(updatedReasons);

      const nonEmptyReasons = updatedReasons.filter(
        (reason) => reason.name.trim() !== '' || reason.description.trim() !== '',
      );

      // Update the agent directly using prevState
      setSelectedAgent((prevState) => {
        if (!prevState) return prevState;
        return {
          ...prevState,
          human_transfer_config: {
            ...prevState.human_transfer_config,
            transfer_reasons: nonEmptyReasons,
          },
        };
      });
    } else {
      setCurrentTransferReasons([DEFAULT_TRANFER_REASON]);

      // Update the agent with empty reasons using prevState
      setSelectedAgent((prevState) => {
        if (!prevState) return prevState;
        return {
          ...prevState,
          human_transfer_config: {
            ...prevState.human_transfer_config,
            transfer_reasons: [],
          },
        };
      });
    }
  };

  useEffect(() => {
    const lastIndex = currentTransferReasons.length - 1;
    if (lastIndex >= 0 && inputRefs.current[lastIndex]) {
      inputRefs.current[lastIndex]?.focus();
    }
  }, [currentTransferReasons.length]);

  const handleEnabledTransferChange = (value: boolean) => {
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        human_transfer_config: {
          ...prevState.human_transfer_config,
          enabled: value,
        },
      };
    });
  };

  const handleEnableIVRInputChange = (value: boolean) => {
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        human_transfer_config: {
          ...prevState.human_transfer_config,
          enable_ivr_input: value,
        },
      };
    });
  };

  const handleSipReferChange = (value: boolean) => {
    if (!selectedAgent) return;

    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        voice_config: {
          ...prevState.voice_config,
          should_transfer_using_sip_refer: value,
        },
      } as Agent;
    });
  };

  const handleTransferSummaryInstructionsChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    const value = e.target.value;
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        human_transfer_config: {
          ...prevState.human_transfer_config,
          transfer_summary_instructions: value,
        },
      };
    });
  };

  const handleCustomCodeEnabledChange = (value: boolean) => {
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        human_transfer_config: {
          ...prevState.human_transfer_config,
          custom_transfer_code: {
            ...prevState.human_transfer_config?.custom_transfer_code,
            enabled: value,
            code:
              prevState.human_transfer_config?.custom_transfer_code?.code ||
              (value ? DEFAULT_CUSTOM_TRANSFER_CODE_TEMPLATE : ''),
          },
        },
      };
    });
  };

  const handleCustomCodeChange = (code: string) => {
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        human_transfer_config: {
          ...prevState.human_transfer_config,
          custom_transfer_code: {
            ...prevState.human_transfer_config?.custom_transfer_code,
            enabled: prevState.human_transfer_config?.custom_transfer_code?.enabled ?? false,
            code: code,
          },
        },
      };
    });
  };

  return (
    <div className="space-y-6">
      <div className="flex items-start justify-between space-x-2">
        <div>
          <SwitchText
            id="transfer-enabled"
            checked={transferEnabled}
            onCheckedChange={handleEnabledTransferChange}
            disabled={isAgentDisabled}
          />
          <BodySmall className="text-gray-500 mt-4">
            When enabled, the agent can transfer the call.
          </BodySmall>
        </div>
        {isUserInGiga && (
          <div className="w-80 h-24">
            <SwitchText
              id="auto-keypad-toggle"
              label="Show IVR options"
              checked={enableIVRInput}
              onCheckedChange={handleEnableIVRInputChange}
              disabled={!transferEnabled || isAgentDisabled}
            />
            {enableIVRInput && transferEnabled && (
              <BodySmall className="text-gray-500 mt-4">
                Each 'w' adds a 0.5 second delay. <br />
                Example: '12www3' = Press 1, press 2, wait 1.5 seconds, press 3.
              </BodySmall>
            )}
          </div>
        )}
      </div>
      <div className="mt-6">
        {isVoiceAgent && (
          <div className="flex items-center space-x-2 mt-2">
            <Checkbox
              id="sip-refer"
              checked={shouldTransferUsingSipRefer}
              onCheckedChange={handleSipReferChange}
              disabled={!transferEnabled || isAgentDisabled}
            />
            <BodySmall className={cn((!transferEnabled || isAgentDisabled) && 'text-secondary')}>
              Transfer call without interruption (SIP REFER)
            </BodySmall>
          </div>
        )}

        <div className="space-y-4 mt-6">
          <div className="space-y-2">
            <BodySmall className={cn(!transferEnabled && 'text-secondary')}>
              Transfer summary instructions
            </BodySmall>
            <Textarea
              placeholder="Optional: Add specific instructions for generating transfer summaries. These instructions will be used to customize the summary that's generated when a call is transferred."
              value={selectedAgent?.human_transfer_config?.transfer_summary_instructions ?? ''}
              onChange={handleTransferSummaryInstructionsChange}
              disabled={!transferEnabled || isAgentDisabled}
              className="min-h-[100px]"
            />
            <BodySmall className="text-gray-500">
              Provide custom instructions for how transfer summaries should be formatted or what
              information they should include.
            </BodySmall>
          </div>
        </div>

        <div className="space-y-4 mt-6">
          <StackedInputs
            items={currentTransferReasons.map((reason) => ({
              primaryValue: reason.description,
              secondaryValue: reason.name,
              tertiaryValue: reason.phone_number,
              quaternaryValue: reason.ivr_input !== undefined ? reason.ivr_input.toString() : '',
            }))}
            onItemChange={(index, field, value) => {
              let mappedField;
              if (field === 'primaryValue') {
                mappedField = TransferFieldNames.DESCRIPTION;
              } else if (field === 'secondaryValue') {
                mappedField = TransferFieldNames.NAME;
              } else if (field === 'tertiaryValue') {
                mappedField = TransferFieldNames.PHONE_NUMBER;
              } else if (field === 'quaternaryValue') {
                mappedField = TransferFieldNames.IVR_INPUT;
              }
              handleTransferReasonChange(
                index,
                mappedField as keyof TransferReason,
                value as string,
              );
            }}
            onItemRemove={handleRemoveTransferReason}
            onItemAdd={handleAddTransferReason}
            primaryLabel="Transfer conversations when..."
            secondaryLabel="Internal tag"
            tertiaryLabel="Transfer to number"
            quaternaryLabel={enableIVRInput ? 'IVR auto input' : undefined}
            primaryPlaceholder="E.g. The customer requests to speak with an agent"
            secondaryPlaceholder="E.g. Agent requested"
            tertiaryPlaceholder="E.g. +1234567890"
            quaternaryPlaceholder={enableIVRInput ? 'None' : undefined}
            primaryWidth="flex-1"
            secondaryWidth="w-[20%]"
            tertiaryWidth="w-[20%]"
            quaternaryWidth={enableIVRInput ? 'w-[10%]' : 'w-0'}
            primaryFieldName="primaryValue"
            secondaryFieldName="secondaryValue"
            tertiaryFieldName="tertiaryValue"
            quaternaryFieldName={enableIVRInput ? 'quaternaryValue' : undefined}
            tertiaryInputType="text"
            quaternaryInputType={enableIVRInput ? 'text' : undefined}
            disableAddButton={currentTransferReasons.some(
              (reason) => reason.name.trim() === '' && reason.description.trim() === '',
            )}
            disableFirstRemoveButton={false}
            disabled={!transferEnabled || isAgentDisabled}
          />
        </div>

        {/* Custom Transfer Code Section - Giga employees only */}
        {isUserInGiga && (
          <div className="space-y-4 mt-6">
            <Accordion type="single" collapsible className="w-full">
              <AccordionItem value="custom-transfer-code" className="border rounded-md px-4">
                <AccordionTrigger className="hover:no-underline">
                  <div className="flex items-center gap-2">
                    <Code className="h-4 w-4" />
                    <span>Custom Transfer Code</span>
                  </div>
                </AccordionTrigger>
                <AccordionContent className="space-y-4 pt-2">
                  <div className="flex items-center justify-between">
                    <SwitchText
                      id="custom-transfer-code-enabled"
                      checked={customTransferCodeEnabled}
                      onCheckedChange={handleCustomCodeEnabledChange}
                      disabled={!transferEnabled || isAgentDisabled}
                    />
                  </div>
                  <BodySmall className="text-gray-500">
                    Write Python code to customize transfer routing based on call context. The code
                    runs after the LLM picks a transfer reason and can override the destination or
                    reject the transfer entirely.
                  </BodySmall>
                  {customTransferCodeEnabled && (
                    <>
                      <div className="h-80 border rounded-md overflow-hidden">
                        <CodeEditor
                          value={customTransferCode}
                          onChange={handleCustomCodeChange}
                          language="python"
                          disabled={!transferEnabled || isAgentDisabled}
                        />
                      </div>
                      <BodySmall className="text-gray-500">
                        <strong>Available variables:</strong> selected_reason_name,
                        available_reasons, from_number, to_number, end_user_id, language
                        <br />
                        <strong>Available imports:</strong> json, httpx, asyncio, datetime
                        <br />
                        <strong>To reject:</strong> return{' '}
                        {`{"store_updates": {"transfer_status": "rejected", "reason": "..."}}`}
                        <br />
                        <strong>Timeout:</strong> 3 seconds (falls back to LLM choice on
                        timeout/error)
                      </BodySmall>
                    </>
                  )}
                </AccordionContent>
              </AccordionItem>
            </Accordion>
          </div>
        )}
      </div>
    </div>
  );
};
