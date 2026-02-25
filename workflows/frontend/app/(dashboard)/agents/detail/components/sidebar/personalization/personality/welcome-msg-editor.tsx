import {
  WelcomeMessage,
  WelcomeMessageConfig,
  AgentType,
  Channel,
  BeginConversationType,
} from '@/app/(dashboard)/agents/types';
import { selectedAgentAtom, selectedChannelAtom } from '@/jotai/agents';
import { cn } from '@/lib/utils';
import { useAtom } from 'jotai';
import { StackedInputs } from '@/components/inputs/StackedInputs';
import { messageVariationsList } from '@/lists/agents/messageVariationsList';
import { InitialSpeaker } from './initial-speaker';
import { BodySmall } from '@/components/typography/brand';
import { welcomeMessageDelayList } from '@/lists/agents/welcomeMessageDelayList';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { Textarea } from '@/components/ui/textarea';
import { useIsAgentLocked } from '@/app/(dashboard)/agents/hooks/useIsAgentLocked';

// Add the constant after imports
const DEFAULT_WELCOME_MESSAGE_CONFIG: WelcomeMessageConfig = {
  welcome_messages: [],
  use_variation: false,
  instructions: '',
};

export const WelcomeMessagesEditor = () => {
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const [channel] = useAtom(selectedChannelAtom);
  const isAgentDisabled = useIsAgentLocked(selectedAgent);

  if (!selectedAgent) return null;

  const welcomeMessageConfig =
    selectedAgent.welcome_message_config || DEFAULT_WELCOME_MESSAGE_CONFIG;

  const welcomeMessages = welcomeMessageConfig.welcome_messages;
  const isAIFirst = selectedAgent.initial_speaker === BeginConversationType.AI_FIRST;
  const isVoiceAgent =
    selectedAgent.agent_type === AgentType.VOICE ||
    (selectedAgent.agent_type === AgentType.MULTI_MODAL && channel === Channel.VOICE);
  const isSmartVariation = welcomeMessageConfig.use_variation;
  const hasMultipleMessages = welcomeMessages.length > 1;
  const canEditWelcomeMessages = !isSmartVariation && !isAgentDisabled;

  // Create dynamic variation options based on message count
  const variationOptions = messageVariationsList.map((option) => ({
    ...option,
    label: hasMultipleMessages
      ? option.value === 'exact_welcome_msg'
        ? 'Exact messages'
        : 'Smart variations'
      : option.label,
  }));

  const handleUpdateWelcomeMessage = (index: number, value: Partial<WelcomeMessage>) => {
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;

      const config = prevState.welcome_message_config || DEFAULT_WELCOME_MESSAGE_CONFIG;

      const newMessages = [...config.welcome_messages];
      newMessages[index] = { ...newMessages[index], ...value };

      return {
        ...prevState,
        welcome_message_config: {
          ...config,
          welcome_messages: newMessages,
        },
      };
    });
  };

  const handleRemoveWelcomeMessage = (index: number) => {
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;

      const config = prevState.welcome_message_config || DEFAULT_WELCOME_MESSAGE_CONFIG;

      return {
        ...prevState,
        welcome_message_config: {
          ...config,
          welcome_messages: config.welcome_messages.filter((_, i) => i !== index),
        },
      };
    });
  };

  const handleAddWelcomeMessage = () => {
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;

      const config = prevState.welcome_message_config || DEFAULT_WELCOME_MESSAGE_CONFIG;

      return {
        ...prevState,
        welcome_message_config: {
          ...config,
          welcome_messages: [...config.welcome_messages, { text: '', delay: 0 }],
        },
      };
    });
  };

  return (
    <div className="space-y-4">
      <div className="flex gap-4 flex-wrap">
        <div className="w-[25%] min-w-[180px]">
          <InitialSpeaker />
        </div>

        <div className="w-[25%] min-w-[180px]">
          <BodySmall isSecondary={isAgentDisabled}>Variation</BodySmall>
          <Select
            value={welcomeMessageConfig.use_variation ? 'smart_variation' : 'exact_welcome_msg'}
            disabled={isAgentDisabled}
            onValueChange={(value) =>
              setSelectedAgent((prevState) => {
                if (!prevState) return prevState;
                const config = prevState.welcome_message_config || DEFAULT_WELCOME_MESSAGE_CONFIG;

                return {
                  ...prevState,
                  welcome_message_config: {
                    ...config,
                    use_variation: value === 'smart_variation',
                  },
                };
              })
            }
          >
            <SelectTrigger className="w-full bg-background dark:bg-neutral-800/50 border-border flex-grow text-xs mt-1 rounded-full">
              <SelectValue placeholder="Select variation" />
            </SelectTrigger>
            <SelectContent>
              {variationOptions.map((option) => (
                <SelectItem key={option.value} value={option.value}>
                  <span className="flex items-center gap-2">
                    {option.icon}
                    {option.label}
                  </span>
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      </div>

      {isAIFirst && (
        <div className={cn('grid transition-all duration-200 ease-in-out grid-rows-[1fr] pt-2')}>
          {isSmartVariation ? (
            <>
              <BodySmall isSecondary={true} className="mt-2">
                Smart variation ignores the scripted welcome messages and uses your instructions to
                craft the opening line.
              </BodySmall>
              <div className="mt-4 space-y-2">
                <BodySmall isSecondary={isAgentDisabled}>Welcome message instructions</BodySmall>
                <BodySmall isSecondary={true} className="text-neutral-500">
                  These instructions are required and power the smart welcome message.
                </BodySmall>
                <Textarea
                  placeholder="Provide the exact guidance for the AI greeting. E.g. 'Introduce Gigaml Concierge and immediately ask how we can help with refunds.'"
                  value={welcomeMessageConfig.instructions}
                  onChange={(e) =>
                    setSelectedAgent((prevState) => {
                      if (!prevState) return prevState;
                      const config =
                        prevState.welcome_message_config || DEFAULT_WELCOME_MESSAGE_CONFIG;

                      return {
                        ...prevState,
                        welcome_message_config: {
                          ...config,
                          instructions: e.target.value,
                        },
                      };
                    })
                  }
                  className="min-h-[100px] bg-background dark:bg-neutral-800/50"
                  disabled={isAgentDisabled}
                />
              </div>
            </>
          ) : (
            <>
              <StackedInputs
                items={welcomeMessages.map((msg) => ({
                  primaryValue: msg.text,
                  tertiaryValue: String(msg?.delay || 0),
                }))}
                onItemChange={(index, field, value) => {
                  if (field === 'primaryValue') {
                    handleUpdateWelcomeMessage(index, {
                      text: String(value),
                    });
                  } else if (field === 'tertiaryValue') {
                    handleUpdateWelcomeMessage(index, {
                      delay: typeof value === 'string' ? parseInt(value, 10) : value,
                    });
                  }
                }}
                onItemRemove={handleRemoveWelcomeMessage}
                onItemAdd={handleAddWelcomeMessage}
                primaryLabel="Welcome message"
                primaryPlaceholder="E.g. Hi, how can I help you?"
                primaryWidth="flex-1"
                secondaryInputType="none"
                tertiaryInputType={isVoiceAgent ? 'none' : 'select'}
                tertiaryPlaceholder="0 seconds"
                tertiaryLabel="Delay"
                tertiaryWidth="w-[180px]"
                tertiarySelectOptions={welcomeMessageDelayList}
                forceEnableRemoveButton={welcomeMessages?.length > 1}
                disableAddButton={welcomeMessages.some((msg) => !msg.text.trim())}
                disableFirstRemoveButton={true}
                disabled={!canEditWelcomeMessages}
              />
              {!isVoiceAgent && (
                <BodySmall isSecondary={true} className="mt-1">
                  Messages are sequentially delayed from the last and cease after receiving a
                  response.
                </BodySmall>
              )}
            </>
          )}
        </div>
      )}
    </div>
  );
};
