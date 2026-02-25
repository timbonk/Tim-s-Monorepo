'use client';

import { getRoomId } from '../../../../actions';
import {
  OpenAIMessage,
  MessageRole,
  ContentItem,
  ToolCallStatus,
  ToolLogs,
} from '../../../../types';
import { MessageList } from './components/message-list';
import Typography from '@/app/components/dashboard/typography';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { selectedAgentAtom, agentInitValuesAtom } from '@/jotai/agents';
import { activeOrgTokenAtom } from '@/jotai/auth';
import {
  LiveKitRoom,
  AgentState,
  RoomAudioRenderer,
  useParticipants,
  useMaybeRoomContext,
  useLocalParticipant,
  useDataChannel,
} from '@livekit/components-react';
import { useKrispNoiseFilter } from '@livekit/components-react/krisp';
import { useRequest } from 'ahooks';
import { useAtomValue, useSetAtom } from 'jotai';
import { MediaDeviceFailure, TranscriptionSegment, RoomEvent, Participant } from 'livekit-client';
import { Mic, MicOff, Loader2, Copy, ChevronDown, ChevronUp } from 'lucide-react';
import React, { useState, useEffect, useCallback, useRef } from 'react';
import { toast } from 'sonner';
import { ChatWarningMessage } from '../chat-window/components/chat-warning-message';
import CodeEditor from '@/components/inputs/CodeEditor';
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '@/components/ui/collapsible';
import RecentTestCalls from './components/recent-test-calls';
import { useStoreRecentTestCall } from '@/jotai/recent-test-calls';

export type ConnectionDetails = {
  serverUrl: string;
  roomName: string;
  participantName: string;
  participantToken: string;
  roomId: string;
};

// Handle media device failures (e.g. no mic permission)
const onDeviceFailure = (error?: MediaDeviceFailure) => {
  console.error('Media device failure:', error);
  alert(
    'Error acquiring camera or microphone permissions. Please make sure you grant the necessary permissions in your browser and reload the tab',
  );
};

const EnableKrispSoundCancellation = ({ agentState }: { agentState: AgentState }) => {
  const { setNoiseFilterEnabled } = useKrispNoiseFilter();
  // Automatically enable Krisp when agent is listening
  useEffect(() => {
    if (agentState === 'listening') {
      setNoiseFilterEnabled(true);
    }
  }, [agentState, setNoiseFilterEnabled]);

  return null;
};

const VoiceChat = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const [agentState, setAgentState] = useState<AgentState>('disconnected');
  const selectedAgent = useAtomValue(selectedAgentAtom);
  const storeRecentTestCall = useStoreRecentTestCall();
  const [initValues, setInitValues] = useState<Record<string, any>>({});

  const {
    data: connectionDetails,
    run: getConnectionDetails,
    error,
    mutate: setConnectionDetails,
  } = useRequest<ConnectionDetails | null, [string, string, Record<string, any> | undefined]>(
    (token, agentId, values) => getRoomId(token, agentId, values),
    {
      ready: !!accessToken,
      refreshDeps: [accessToken!, selectedAgent?.id],
      manual: true,
    },
  );

  // Toggle recording (i.e. connect/disconnect)
  const toggleRecording = useCallback(
    async (initValues: Record<string, any>) => {
      if (agentState === 'disconnected') {
        // Store the init values for display
        setInitValues(initValues);
        // Ensure environment is set for test calls
        const enhancedInitValues = {
          ...initValues,
          environment: initValues.environment || 'dev', // Default to dev for web UI test calls
        };
        getConnectionDetails(accessToken!, selectedAgent?.id!, enhancedInitValues);
        setAgentState('connecting');
      } else {
        // Clean up the connection details when disconnecting
        setAgentState('disconnected');
        // Reset connection details to force getting a new room next time
        setConnectionDetails(null);
        // Clear init values
        setInitValues({});
      }
    },
    [agentState, getConnectionDetails, accessToken, selectedAgent?.id, setConnectionDetails],
  );

  return (
    <Card className="h-full border-none rounded-none flex flex-col">
      <LiveKitRoom
        token={connectionDetails?.participantToken}
        serverUrl={connectionDetails?.serverUrl}
        connect={agentState !== 'disconnected'}
        audio={true}
        video={false}
        onMediaDeviceFailure={onDeviceFailure}
        onConnected={() => {
          setAgentState('listening');
          // Store the test call for recent calls list
          if (
            connectionDetails?.roomName &&
            selectedAgent?.id &&
            selectedAgent?.agent_template?.id &&
            selectedAgent?.name
          ) {
            storeRecentTestCall(
              connectionDetails.roomName,
              selectedAgent.id,
              selectedAgent.agent_template.id,
              selectedAgent.name,
            );
          }
        }}
        onDisconnected={() => {
          setAgentState('disconnected');
        }}
        className="h-full"
      >
        <RoomAudioRenderer />

        <div className="flex-1 flex flex-col justify-between items-center h-full pb-12 relative">
          <EnableKrispSoundCancellation agentState={agentState} />
          {agentState === 'listening' ? (
            <>
              <RoomIdDisplay
                roomId={connectionDetails?.roomName ?? undefined}
                agentState={agentState}
              />
              <ChatWarningMessage />
              <Transcriptions initValues={initValues} />
              <div className="absolute w-full bottom-0 left-0 right-0 p-4">
                <div className="border-t w-full flex justify-center gap-4 pt-4">
                  <MuteButton />
                  <Button variant="destructive" onClick={() => toggleRecording({})}>
                    <Typography type="p">End call</Typography>
                  </Button>
                </div>
              </div>
            </>
          ) : (
            <EmptyState onClick={toggleRecording} agentState={agentState} />
          )}
        </div>
      </LiveKitRoom>
      {error?.message && (
        <div className="p-2 bg-red-900/50 text-red-200 text-sm text-center">{error.message}</div>
      )}
    </Card>
  );
};

export default VoiceChat;

const generateInitValues = (
  initializationSchema: Record<string, any> | undefined | null,
  initValues: Record<string, any> | undefined,
) => {
  if (!initializationSchema) return {};
  const defaultValues: Record<string, any> = {};
  for (const key in initializationSchema) {
    const field = initializationSchema[key];
    if (initValues && Object.hasOwn(initValues, key)) {
      defaultValues[key] = initValues[key];
    } else if (Object.hasOwn(field, 'default')) {
      defaultValues[key] = field.default;
    } else if (field.type === 'boolean') {
      defaultValues[key] = false; // Default to false for booleans
    } else if (field.type === 'number') {
      defaultValues[key] = 0; // Default to 0 for numbers
    } else {
      defaultValues[key] = ''; // Default to empty string for other types
    }
  }
  return defaultValues;
};

const EmptyState = ({
  onClick,
  agentState,
}: {
  onClick: (initValues: Record<string, any>) => void;
  agentState: AgentState;
}) => {
  const participants = useParticipants();
  const isLoading = agentState === 'connecting' && participants.length < 2;
  const selectedAgent = useAtomValue(selectedAgentAtom);
  const [isInitValuesOpen, setIsInitValuesOpen] = useState(false);
  const allInitValues = useAtomValue(agentInitValuesAtom);
  const setAllInitValues = useSetAtom(agentInitValuesAtom);

  const handleInitValuesChange = (value: string) => {
    if (!selectedAgent?.id) return;
    try {
      const parsedValues = JSON.parse(value);
      setAllInitValues((prev) => ({
        ...prev,
        [selectedAgent.id]: parsedValues,
      }));
    } catch (e) {
      // Keep the invalid JSON in the editor but don't update the state
      console.error('Invalid JSON in initialization values:', e);
    }
  };

  const initValues = React.useMemo(() => {
    const oldInitValues = selectedAgent?.id ? allInitValues?.[selectedAgent.id] : undefined;
    return generateInitValues(selectedAgent?.initialization_schema?.properties, oldInitValues);
  }, [selectedAgent?.initialization_schema, allInitValues, selectedAgent?.id]);
  const editorValues = React.useMemo(() => JSON.stringify(initValues, null, 2), [initValues]);

  return (
    <div className="h-full w-full">
      <RoomIdDisplay roomId={undefined} agentState={agentState} />
      <div className="h-full w-full flex flex-col justify-center">
        <div className="flex flex-col text-center items-center justify-center gap-5 w-full px-4">
          <div className="flex flex-col items-center gap-4">
            <Mic size={48} />
            <div>Test your agent</div>
            <Button className="w-24" variant="outline" onClick={() => onClick(initValues)}>
              Test
              {isLoading ? <Loader2 className="ml-2 animate-spin" size={24} /> : ''}
            </Button>
          </div>

          {selectedAgent?.initialization_schema && (
            <Collapsible
              open={isInitValuesOpen}
              onOpenChange={setIsInitValuesOpen}
              className="w-full"
            >
              <div className="flex justify-center w-full">
                <CollapsibleTrigger className="flex items-center justify-center gap-2 text-sm text-secondary hover:text-primary">
                  Initialization values (Optional)
                  {isInitValuesOpen ? (
                    <ChevronUp className="h-4 w-4" />
                  ) : (
                    <ChevronDown className="h-4 w-4" />
                  )}
                </CollapsibleTrigger>
              </div>
              <CollapsibleContent className="mt-2 w-full">
                <div className="h-[200px] border rounded-md w-full">
                  <CodeEditor
                    value={editorValues}
                    onChange={handleInitValuesChange}
                    language="json"
                    placeholder="Enter initialization values..."
                    className="text-left w-full"
                    customJSONSchema={selectedAgent?.initialization_schema}
                  />
                </div>
              </CollapsibleContent>
            </Collapsible>
          )}
        </div>
      </div>
    </div>
  );
};

const DEFAULT_STATUS_COLOR = { text: 'text-secondary', dot: 'bg-border' };
const STATUS_COLORS: Record<AgentState, { text: string; dot: string }> = {
  listening: {
    text: 'text-emerald-600 dark:text-emerald-500',
    dot: 'bg-emerald-600 dark:bg-emerald-500',
  },
  speaking: {
    text: 'text-emerald-600 dark:text-emerald-500',
    dot: 'bg-emerald-600 dark:bg-emerald-500',
  },
  thinking: {
    text: 'text-blue-600 dark:text-blue-500',
    dot: 'bg-blue-600 dark:bg-blue-500',
  },
  connecting: {
    text: 'text-amber-600 dark:text-amber-500',
    dot: 'bg-amber-600 dark:bg-amber-500',
  },
  initializing: {
    text: 'text-amber-600 dark:text-amber-500',
    dot: 'bg-amber-600 dark:bg-amber-500',
  },
  'pre-connect-buffering': {
    text: 'text-amber-600 dark:text-amber-500',
    dot: 'bg-amber-600 dark:bg-amber-500',
  },
  idle: {
    text: 'text-secondary',
    dot: 'bg-border',
  },
  failed: {
    text: 'text-red-600 dark:text-red-500',
    dot: 'bg-red-600 dark:bg-red-500',
  },
  disconnected: {
    text: 'text-secondary',
    dot: 'bg-border',
  },
};

const STATUS_TEXT: Record<AgentState, string> = {
  listening: 'connected',
  speaking: 'speaking',
  thinking: 'thinking',
  connecting: 'connecting',
  initializing: 'initializing',
  'pre-connect-buffering': 'buffering',
  idle: 'idle',
  failed: 'failed',
  disconnected: 'disconnected',
};

const RoomIdDisplay = ({ roomId, agentState }: { roomId?: string; agentState: AgentState }) => {
  const colors = STATUS_COLORS[agentState] ?? DEFAULT_STATUS_COLOR;
  const statusText = STATUS_TEXT[agentState] ?? agentState;

  // Truncate room ID similar to agent_template ID formatting
  const truncatedRoomId = roomId && roomId.length > 10 ? `${roomId.substring(0, 10)}...` : roomId;

  return (
    <div className="flex flex-shrink-0 border-b border-border/30 w-full px-4 py-2.5 justify-between items-center">
      <div className="flex items-center gap-2 h-8">
        <Mic className="h-4 w-4 text-primary" />
        <span className="text text-primary">Test Agent</span>
        <div className={`w-1 h-1 rounded-full ${colors.dot}`} />
        <span className={`text-[11px] ${colors.text} capitalize`}>{statusText}</span>
        {roomId && (
          <div
            onClick={() => {
              navigator.clipboard.writeText(roomId);
              toast.success('Call ID copied to clipboard');
            }}
            className="flex items-center gap-1 hover:text-primary hover:cursor-pointer ml-1 group"
            title="Copy room ID"
          >
            <span className="text-[11px] text-secondary group-hover:text-primary">
              {truncatedRoomId}
            </span>
            <Copy className="h-3 w-3 text-secondary group-hover:text-primary" />
          </div>
        )}
      </div>
      <div className="flex items-center h-8">
        <RecentTestCalls />
      </div>
    </div>
  );
};

const Transcriptions = ({ initValues }: { initValues: Record<string, any> }) => {
  const room = useMaybeRoomContext();
  const [messages, setMessages] = useState<OpenAIMessage[]>([]);
  const [interruptedIds, setInterruptIds] = useState<Set<string>>(new Set());
  const [currentToolCall, setCurrentToolCall] = useState<{
    id: string;
    name: string;
    status: ToolCallStatus.PROCESSING | ToolCallStatus.COMPLETE;
  } | null>(null);

  // Set it to complete after a short time
  const isMounted = useRef(true);
  // Queue to store tool logs that arrive before their corresponding messages
  const toolLogsQueue = useRef<ToolLogs[]>([]);

  useEffect(() => {
    return () => {
      isMounted.current = false;
    };
  }, []);

  // Add initialization values as a system message when initValues are provided
  useEffect(() => {
    if (Object.keys(initValues).length > 0) {
      const initMessage: OpenAIMessage = {
        id: `init-${Date.now()}`,
        role: MessageRole.SYSTEM,
        content: [
          {
            type: 'text',
            text: `Initialization values:\n\n${JSON.stringify(initValues, null, 2)}`,
          },
        ],
        final: true,
      };

      setMessages((prev) => {
        // Check if we already have an initialization message to avoid duplicates
        const hasInitMessage = prev.some((msg) => msg.id?.startsWith('init-'));
        if (hasInitMessage) {
          return prev;
        }
        return [initMessage, ...prev];
      });
    }
  }, [initValues]);

  // Tool call handler using useDataChannel
  useDataChannel('tool_logs', (msg) => {
    // Convert UTF-8 bytes to string
    const bytes = new Uint8Array(msg.payload);
    const text = new TextDecoder().decode(bytes);

    try {
      // Parse the tool log
      const toolLog = JSON.parse(text) as ToolLogs;

      // Add to queue - polling will handle matching
      toolLogsQueue.current.push(toolLog);
    } catch (error) {
      console.error('Error parsing tool_logs message:', error);
    }
  });

  // Tool call handler using useDataChannel
  useDataChannel('tools', (msg) => {
    // Convert UTF-8 bytes to string
    const bytes = new Uint8Array(msg.payload);
    const text = new TextDecoder().decode(bytes);

    try {
      // Parse the received message
      const receivedMessages = JSON.parse(text) as OpenAIMessage[];

      // Find any tool calls in the messages
      for (const message of receivedMessages) {
        if (message.role === MessageRole.ASSISTANT && (message.tool_calls?.length ?? 0) > 0) {
          const toolCall = message?.tool_calls?.[0]; // Just use the first tool call
          if (!toolCall) return;

          setCurrentToolCall({
            id: toolCall.id,
            name: toolCall.function?.name || 'unknown_tool',
            status: ToolCallStatus.PROCESSING,
          });

          // Add the tool call message to our messages stream
          setMessages((oldMessages) => {
            return [
              ...oldMessages,
              {
                role: MessageRole.ASSISTANT,
                content: '', // Empty content as we'll display the tool call UI instead
                id: toolCall.id,
                tool_calls: [toolCall], // Store the full tool call data
                tool_call_id: toolCall.id,
                final: true,
              },
            ];
          });

          setTimeout(() => {
            if (isMounted.current) {
              setCurrentToolCall((prev) =>
                prev ? { ...prev, status: ToolCallStatus.COMPLETE } : null,
              );

              setTimeout(() => {
                if (isMounted.current) {
                  setCurrentToolCall(null);
                }
              }, 1500);
            }
          }, 500);

          break; // Just handle the first tool call we find
        }

        if (message.role === MessageRole.TOOL) {
          const toolCallContent = message?.content;
          if (!toolCallContent) return;

          // Add the tool call message to our messages stream
          setMessages((oldMessages) => {
            // Ensure content is properly formatted
            let formattedContent: ContentItem[] = [];

            if (typeof toolCallContent === 'string') {
              formattedContent = [{ type: 'text', text: toolCallContent }];
            } else if (Array.isArray(toolCallContent)) {
              formattedContent = toolCallContent as ContentItem[];
            }

            return [
              ...oldMessages,
              {
                role: MessageRole.TOOL,
                content: formattedContent,
                tool_call_id: message.tool_call_id,
                tool_calls: null,
                logs: null, // Polling will attach logs if available
              },
            ];
          });
        }
      }
    } catch (error) {
      console.error('Error parsing tool message:', error);
    }
  });

  useEffect(() => {
    if (!room) return;

    const updateTranscriptions = (segments: TranscriptionSegment[], participant?: Participant) => {
      const isAgentSpeaking = participant?.identity.includes('agent');
      const role: MessageRole = isAgentSpeaking ? MessageRole.ASSISTANT : MessageRole.USER;

      const thisMessage = segments[segments.length - 1];

      // When a message has been interrupted, we do not want to render it.
      if (interruptedIds.has(thisMessage.id)) return;

      setMessages((oldMessages) => {
        const oldMessage: OpenAIMessage | undefined = oldMessages[oldMessages.length - 1];
        const content = thisMessage?.text.trim();

        const isSameId = oldMessage?.id === thisMessage.id;

        // Append it when it's a new segment or it's the first segment
        if (!isSameId || !oldMessage) {
          const isInterrupt =
            role === 'user' && oldMessage?.role === 'assistant' && !oldMessage?.final;
          if (isInterrupt) {
            setInterruptIds((oldinterruptedIds) => new Set(oldinterruptedIds.add(oldMessage.id!)));
          }
          return [
            ...oldMessages,
            {
              role: role,
              content,
              id: thisMessage.id,
              final: thisMessage?.final,
            },
          ];
        } else {
          // Replace it when it's the same speaker
          return [
            ...oldMessages.slice(0, -1),
            {
              role: role,
              content,
              id: thisMessage.id,
              final: oldMessage.final,
            },
          ];
        }
      });
    };

    room.on(RoomEvent.TranscriptionReceived, updateTranscriptions);
    return () => {
      room.off(RoomEvent.TranscriptionReceived, updateTranscriptions);
    };
  }, [room, messages, interruptedIds]);

  // Poll every 2 seconds to match logs with messages
  useEffect(() => {
    const interval = setInterval(() => {
      // Skip if no logs in queue
      if (toolLogsQueue.current.length === 0) return;

      setMessages((oldMessages) => {
        const updatedMessages = [...oldMessages];
        const matchedLogIndices: number[] = [];

        // Check each message for potential log matches
        for (let i = 0; i < updatedMessages.length; i++) {
          const message = updatedMessages[i];

          // Only check TOOL messages without logs
          if (
            message.role === MessageRole.TOOL &&
            !message.logs &&
            message.content &&
            Array.isArray(message.content) &&
            message.content[0]?.type === 'text'
          ) {
            const messageText = message.content[0].text;

            // Find matching log in queue
            const logIndex = toolLogsQueue.current.findIndex((log) => log.output === messageText);

            if (logIndex !== -1) {
              // Found a match - update the message
              updatedMessages[i] = {
                ...message,
                logs: toolLogsQueue.current[logIndex],
              };
              matchedLogIndices.push(logIndex);
            }
          }
        }

        // Remove matched logs from queue
        if (matchedLogIndices.length > 0) {
          toolLogsQueue.current = toolLogsQueue.current.filter(
            (_, index) => !matchedLogIndices.includes(index),
          );
        }

        return updatedMessages;
      });
    }, 2000); // Poll every 2 seconds

    return () => clearInterval(interval);
  }, []);

  return (
    <div className="p-4 h-full overflow-y-auto scrollbar-hide w-full">
      <MessageList messages={messages} isLive={true} />
    </div>
  );
};

const MuteButton = () => {
  const localParticipant = useLocalParticipant().localParticipant;
  const [isMuted, setIsMuted] = useState(false);

  const toggleMute = useCallback(() => {
    if (localParticipant) {
      const newMutedState = !isMuted;
      localParticipant.setMicrophoneEnabled(!newMutedState);
      setIsMuted(newMutedState);
    }
  }, [localParticipant, isMuted]);

  return (
    <Button variant="outline" onClick={toggleMute} className="flex items-center gap-2">
      {isMuted ? <MicOff size={16} /> : <Mic size={16} />}
      {isMuted ? 'Unmute' : 'Mute'}
    </Button>
  );
};
