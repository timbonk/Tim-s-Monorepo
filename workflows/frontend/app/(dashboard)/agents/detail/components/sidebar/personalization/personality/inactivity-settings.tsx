import {
  AgentType,
  InactivityStep,
  InitialInactivityConfig,
  InactivityConfig,
} from '@/app/(dashboard)/agents/types';
import { StackedInputs } from '@/components/inputs/StackedInputs';
import { BodySmall } from '@/components/typography/brand';
import { Checkbox } from '@/components/ui/checkbox';
import { Input } from '@/components/ui/input';
import { SwitchText } from '@/components/ui/switch-text';
import { selectedAgentAtom, selectedChannelAtom } from '@/jotai/agents';
import { Channel } from '@/app/(dashboard)/agents/types';
import { cn } from '@/lib/utils';
import { inactivityChatDurationList } from '@/lists/agents/inactivityChatDurationList';
import { inactivityVoiceDurationList } from '@/lists/agents/inactivityVoiceDurationList';
import { useAtom, useAtomValue } from 'jotai';
import { useEffect, useMemo } from 'react';
import { useIsAgentLocked } from '@/app/(dashboard)/agents/hooks/useIsAgentLocked';

export const InactivitySettings = () => {
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const channel = useAtomValue(selectedChannelAtom);
  const isAgentDisabled = useIsAgentLocked(selectedAgent);

  const isChat =
    selectedAgent?.agent_type === AgentType.CHAT ||
    (selectedAgent?.agent_type === AgentType.MULTI_MODAL && channel === Channel.CHAT);
  const inactivityList = useMemo(
    () => (isChat ? inactivityChatDurationList : inactivityVoiceDurationList),
    [isChat],
  );

  useEffect(() => {
    // Only add a step if there are no steps at all and the agent exists
    if (selectedAgent?.inactivity_config?.steps?.length === 0) {
      addStep();
    }
  }, [selectedAgent?.inactivity_config?.steps?.length]); // Add dependency to prevent unnecessary calls

  // Return early if no agent or inactivity config
  if (!selectedAgent || !selectedAgent.inactivity_config) return null;

  const inactivityConfig = selectedAgent.inactivity_config;
  const isEnabled = inactivityConfig?.enabled ?? false;
  const steps = inactivityConfig?.steps ?? [];
  const closeAtEnd = inactivityConfig?.close_at_end ?? false;
  const isDisabled = !isEnabled || isAgentDisabled;

  // Initial (pre-user-message) inactivity config
  const initialCfg = inactivityConfig?.initial;
  const initialEnabled = initialCfg?.enabled ?? false;
  const initialSteps = initialCfg?.steps ?? [];
  const initialTimeout = initialCfg?.timeout ?? 10;
  const initialCloseAtEnd = initialCfg?.close_at_end ?? false;

  // Dynamic vs fixed timeout toggle (for regular inactivity only)
  const useDynamicTimeout = inactivityConfig?.use_dynamic_timeout ?? true;

  const handleEnableChange = (checked: boolean) => {
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        inactivity_config: {
          ...prevState.inactivity_config,
          enabled: checked,
          steps: prevState.inactivity_config?.steps || [],
          close_at_end: prevState.inactivity_config?.close_at_end || false,
        },
      };
    });
  };

  const handleCloseAtEndChange = (checked: boolean) => {
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        inactivity_config: {
          ...prevState.inactivity_config,
          close_at_end: checked,
          steps: prevState.inactivity_config?.steps || [],
          enabled: prevState.inactivity_config?.enabled || false,
        },
      };
    });
  };

  const handleTimeoutChange = (field: 'min_timeout' | 'max_timeout', value: string) => {
    const numValue = parseInt(value, 10);
    if (isNaN(numValue) || numValue < 1) return;

    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        inactivity_config: {
          ...prevState.inactivity_config,
          [field]: numValue,
          enabled: prevState.inactivity_config?.enabled || false,
          steps: prevState.inactivity_config?.steps || [],
          close_at_end: prevState.inactivity_config?.close_at_end || false,
        },
      };
    });
  };

  const handleDynamicTimeoutToggle = (checked: boolean) => {
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        inactivity_config: {
          ...prevState.inactivity_config,
          use_dynamic_timeout: checked,
          enabled: prevState.inactivity_config?.enabled || false,
          steps: prevState.inactivity_config?.steps || [],
          close_at_end: prevState.inactivity_config?.close_at_end || false,
        },
      };
    });
  };

  const handleStepTimeoutChange = (index: number, value: string) => {
    const numValue = parseInt(value, 10);
    if (isNaN(numValue) || numValue < 1) return;

    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      const newSteps = [...(prevState?.inactivity_config?.steps || [])];
      newSteps[index] = {
        ...newSteps[index],
        timeout: numValue,
      };

      return {
        ...prevState,
        inactivity_config: {
          ...prevState.inactivity_config,
          steps: newSteps,
          enabled: prevState.inactivity_config?.enabled || false,
          close_at_end: prevState.inactivity_config?.close_at_end || false,
        },
      };
    });
  };

  const handleStepChange = (index: number, field: keyof InactivityStep, value: any) => {
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      const newSteps = [...(prevState?.inactivity_config?.steps || [])];

      newSteps[index] = {
        ...newSteps[index],
        [field]: value,
      };

      return {
        ...prevState,
        inactivity_config: {
          ...prevState.inactivity_config,
          steps: newSteps,
          enabled: prevState.inactivity_config?.enabled || false,
          close_at_end: prevState.inactivity_config?.close_at_end || false,
        },
      };
    });
  };

  const addStep = () => {
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;

      return {
        ...prevState,
        inactivity_config: {
          ...prevState.inactivity_config,
          steps: [
            ...(prevState?.inactivity_config?.steps || []),
            {
              timeout: 30,
              sample_messages: [],
            },
          ],
          enabled: prevState.inactivity_config?.enabled || false,
          close_at_end: prevState.inactivity_config?.close_at_end || false,
        },
      };
    });
  };

  // ===== Initial (pre-user-message) handlers =====
  const handleInitialEnableChange = (checked: boolean) => {
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      const prevIC = prevState.inactivity_config as InactivityConfig;
      const prevInitial = (prevIC?.initial || {
        enabled: false,
        steps: [],
        timeout: 10,
        close_at_end: false,
      }) as InitialInactivityConfig;
      return {
        ...prevState,
        inactivity_config: {
          ...prevIC,
          initial: {
            enabled: checked,
            steps: prevInitial.steps || [],
            timeout: typeof prevInitial.timeout === 'number' ? prevInitial.timeout : 10,
            close_at_end: !!prevInitial.close_at_end,
          },
        },
      };
    });
  };

  const handleInitialTimeoutChange = (value: string) => {
    const numValue = parseInt(value, 10);
    if (isNaN(numValue) || numValue < 1) return;
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      const prevIC = prevState.inactivity_config as InactivityConfig;
      const prevInitial = (prevIC?.initial || {
        enabled: false,
        steps: [],
        timeout: 10,
        close_at_end: false,
      }) as InitialInactivityConfig;
      return {
        ...prevState,
        inactivity_config: {
          ...prevIC,
          initial: {
            enabled: prevInitial.enabled ?? false,
            steps: prevInitial.steps || [],
            timeout: numValue,
            close_at_end: !!prevInitial.close_at_end,
          },
        },
      };
    });
  };

  const handleInitialStepChange = (index: number, field: keyof InactivityStep, value: any) => {
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      const prevIC = prevState.inactivity_config as InactivityConfig;
      const prevInitial = (prevIC?.initial || {
        enabled: false,
        steps: [],
        timeout: 10,
        close_at_end: false,
      }) as InitialInactivityConfig;
      const newSteps = [...(prevInitial.steps || [])];
      newSteps[index] = {
        ...newSteps[index],
        [field]: value,
      };
      return {
        ...prevState,
        inactivity_config: {
          ...prevIC,
          initial: {
            enabled: prevInitial.enabled ?? false,
            steps: newSteps,
            timeout: typeof prevInitial.timeout === 'number' ? prevInitial.timeout : 10,
            close_at_end: !!prevInitial.close_at_end,
          },
        },
      };
    });
  };

  const addInitialStep = () => {
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      const prevIC = prevState.inactivity_config as InactivityConfig;
      const prevInitial = (prevIC?.initial || {
        enabled: false,
        steps: [],
        timeout: 10,
        close_at_end: false,
      }) as InitialInactivityConfig;
      return {
        ...prevState,
        inactivity_config: {
          ...prevIC,
          initial: {
            enabled: prevInitial.enabled ?? false,
            steps: [...(prevInitial.steps || []), { timeout: 30, sample_messages: [] }],
            timeout: typeof prevInitial.timeout === 'number' ? prevInitial.timeout : 10,
            close_at_end: !!prevInitial.close_at_end,
          },
        },
      };
    });
  };

  const removeInitialStep = (index: number) => {
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      const prevIC = prevState.inactivity_config as InactivityConfig;
      const prevInitial = (prevIC?.initial || {
        enabled: false,
        steps: [],
        timeout: 10,
        close_at_end: false,
      }) as InitialInactivityConfig;
      const filtered = (prevInitial.steps || []).filter(
        (_: InactivityStep, i: number) => i !== index,
      );
      return {
        ...prevState,
        inactivity_config: {
          ...prevIC,
          initial: {
            enabled: prevInitial.enabled ?? false,
            steps: filtered,
            timeout: typeof prevInitial.timeout === 'number' ? prevInitial.timeout : 10,
            close_at_end: !!prevInitial.close_at_end,
          },
        },
      };
    });
  };

  const handleInitialCloseAtEndChange = (checked: boolean) => {
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      const prevIC = prevState.inactivity_config as InactivityConfig;
      const prevInitial = (prevIC?.initial || {
        enabled: false,
        steps: [],
        timeout: 10,
        close_at_end: false,
      }) as InitialInactivityConfig;
      return {
        ...prevState,
        inactivity_config: {
          ...prevIC,
          initial: {
            enabled: prevInitial.enabled ?? false,
            steps: prevInitial.steps || [],
            timeout: typeof prevInitial.timeout === 'number' ? prevInitial.timeout : 10,
            close_at_end: checked,
          },
        },
      };
    });
  };

  const removeStep = (index: number) => {
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        inactivity_config: {
          ...prevState.inactivity_config,
          steps: (prevState?.inactivity_config?.steps || []).filter((_, i) => i !== index),
          enabled: prevState.inactivity_config?.enabled || false,
          close_at_end: prevState.inactivity_config?.close_at_end || false,
        },
      };
    });
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center space-x-2">
        <SwitchText
          id="inactivty-enabled"
          checked={isEnabled}
          onCheckedChange={handleEnableChange}
          disabled={isAgentDisabled}
        />
      </div>
      <BodySmall className="text-gray-500 mt-4" isSecondary={isAgentDisabled}>
        When inactivity is detected, the agent waits within your configured timeout range, then
        sends the next message in sequence—lightly adapted to match the current conversation
        context.
      </BodySmall>

      {/* Toggle between AI-powered dynamic timeout and fixed per-step timeout */}
      <div className="flex items-center space-x-2 pt-2">
        <Checkbox
          id="use-dynamic-timeout"
          checked={useDynamicTimeout}
          onCheckedChange={handleDynamicTimeoutToggle}
          disabled={!isEnabled || isAgentDisabled}
        />
        <BodySmall className={cn((!isEnabled || isAgentDisabled) && 'text-secondary')}>
          Use AI-powered dynamic timeout
        </BodySmall>
      </div>
      <BodySmall className="text-gray-500" isSecondary={isDisabled}>
        {useDynamicTimeout
          ? 'AI determines the wait time based on conversation context within your configured range.'
          : 'Each check-in message uses its own fixed timeout.'}
      </BodySmall>

      {/* Conditional rendering based on timeout mode */}
      {useDynamicTimeout ? (
        <>
          {/* Dynamic mode: show min/max range before messages */}
          <div className="text-gray-500">
            <BodySmall isSecondary={isDisabled} className="pb-2">
              The agent waits a time within this range before sending the next check-in message.
            </BodySmall>

            <div className="space-y-2">
              <div className="grid grid-cols-2 gap-3">
                {[
                  {
                    field: 'min_timeout' as const,
                    label: 'Min Timeout (seconds)',
                    max: 600,
                    defaultValue: 15,
                  },
                  {
                    field: 'max_timeout' as const,
                    label: 'Max Timeout (seconds)',
                    max: 1200,
                    defaultValue: 300,
                  },
                ].map(({ field, label, max, defaultValue }) => (
                  <div key={field}>
                    <BodySmall
                      isSecondary={isDisabled}
                      className={cn(`${isDisabled ? 'text-secondary' : 'text-primary'}`)}
                    >
                      {label}
                    </BodySmall>
                    <Input
                      type="number"
                      min="1"
                      max={max}
                      value={inactivityConfig?.[field] || defaultValue}
                      onChange={(e) => handleTimeoutChange(field, e.target.value)}
                      disabled={!isEnabled || isAgentDisabled}
                      className={cn(
                        'h-8',
                        !isEnabled || isAgentDisabled ? 'text-secondary' : 'text-primary',
                      )}
                    />
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Dynamic mode: messages without per-step timeout */}
          <StackedInputs
            items={steps.map((step) => ({
              primaryValue: step.sample_messages.join('\n'),
            }))}
            onItemChange={(index, field, value) => {
              if (field === 'primaryValue') {
                handleStepChange(
                  index,
                  'sample_messages',
                  String(value)
                    .split('\n')
                    .filter((msg) => msg.trim() !== ''),
                );
              }
            }}
            onItemRemove={removeStep}
            onItemAdd={addStep}
            primaryLabel="Sample of what the agent may say"
            primaryPlaceholder="E.g. Hi, are you still there?"
            primaryWidth="flex-1"
            disableAddButton={steps.some(
              (step) => !step.sample_messages || step.sample_messages.length === 0,
            )}
            secondaryInputType="none"
            hideAddButton={false}
            disableFirstRemoveButton={true}
            disabled={isDisabled}
          />
        </>
      ) : (
        <>
          {/* Fixed mode: per-step timeout + message */}
          <StackedInputs
            items={steps.map((step) => ({
              primaryValue: step.sample_messages.join('\n'),
              secondaryValue: (step.timeout ?? 30).toString(),
            }))}
            onItemChange={(index, field, value) => {
              if (field === 'primaryValue') {
                handleStepChange(
                  index,
                  'sample_messages',
                  String(value)
                    .split('\n')
                    .filter((msg) => msg.trim() !== ''),
                );
              } else if (field === 'secondaryValue') {
                handleStepTimeoutChange(index, String(value));
              }
            }}
            onItemRemove={removeStep}
            onItemAdd={addStep}
            primaryLabel="Sample of what the agent may say"
            primaryPlaceholder="E.g. Hi, are you still there?"
            primaryWidth="flex-1"
            secondaryInputType="text"
            secondaryLabel="Timeout (s)"
            secondaryPlaceholder="30"
            secondaryWidth="w-24"
            disableAddButton={steps.some(
              (step) => !step.sample_messages || step.sample_messages.length === 0,
            )}
            hideAddButton={false}
            disableFirstRemoveButton={true}
            disabled={isDisabled}
          />
        </>
      )}

      <div className="flex items-center space-x-2 mt-2">
        <Checkbox
          id="sip-refer"
          checked={closeAtEnd}
          onCheckedChange={handleCloseAtEndChange}
          disabled={!isEnabled || isAgentDisabled}
        />
        <BodySmall className={cn((!isEnabled || isAgentDisabled) && 'text-secondary')}>
          Close conversation after the last inactivity message
        </BodySmall>
      </div>

      {/* Initial (pre-user-message) inactivity section */}
      {isEnabled && (
        <div className="space-y-4 pt-6 border-t border-neutral-800">
          <div className="flex items-center space-x-2">
            <SwitchText
              id="initial-inactivity-enabled"
              checked={initialEnabled}
              onCheckedChange={handleInitialEnableChange}
              disabled={isAgentDisabled}
            />
            <BodySmall className={cn(isAgentDisabled && 'text-secondary')}>
              Before first user message
            </BodySmall>
          </div>
          <BodySmall className="text-gray-500" isSecondary={isAgentDisabled}>
            Use a distinct, shorter check-in if we haven’t heard anything yet.
          </BodySmall>

          <StackedInputs
            items={(initialSteps || []).map((step) => ({
              primaryValue: (step.sample_messages || []).join('\n'),
            }))}
            onItemChange={(index, field, value) => {
              if (field === 'primaryValue') {
                const arr = String(value)
                  .split('\n')
                  .map((m) => m.trim())
                  .filter((m) => m !== '');
                handleInitialStepChange(index, 'sample_messages', arr);
              }
            }}
            onItemRemove={removeInitialStep}
            onItemAdd={addInitialStep}
            primaryLabel="Initial inactivity message(s)"
            primaryPlaceholder="E.g. Sorry, I may not be able to hear you. Could you speak up?"
            primaryWidth="flex-1"
            disableAddButton={(initialSteps || []).some(
              (step) => !step.sample_messages || step.sample_messages.length === 0,
            )}
            secondaryInputType="none"
            hideAddButton={false}
            disableFirstRemoveButton={true}
            disabled={!initialEnabled || isAgentDisabled}
          />

          <div className="text-gray-500">
            <BodySmall isSecondary={!initialEnabled || isAgentDisabled} className="pb-2">
              The agent waits this long before sending the first check-in message.
            </BodySmall>
            <div>
              <BodySmall
                isSecondary={!initialEnabled || isAgentDisabled}
                className={cn(
                  `${!initialEnabled || isAgentDisabled ? 'text-secondary' : 'text-primary'}`,
                )}
              >
                Initial Timeout (seconds)
              </BodySmall>
              <Input
                type="number"
                min="1"
                max={600}
                value={initialTimeout}
                onChange={(e) => handleInitialTimeoutChange(e.target.value)}
                disabled={!initialEnabled || isAgentDisabled}
                className={cn(
                  'h-8',
                  !initialEnabled || isAgentDisabled ? 'text-secondary' : 'text-primary',
                )}
              />
            </div>
          </div>

          <div className="flex items-center space-x-2 mt-2">
            <Checkbox
              id="initial-close-at-end"
              checked={initialCloseAtEnd}
              onCheckedChange={handleInitialCloseAtEndChange}
              disabled={!initialEnabled || isAgentDisabled}
            />
            <BodySmall className={cn((!initialEnabled || isAgentDisabled) && 'text-secondary')}>
              Close conversation after the last initial inactivity message
            </BodySmall>
          </div>
        </div>
      )}
    </div>
  );
};
