'use client';

import { MessageList } from '../voice-chat/components/message-list';
import { ChatInputField } from './components/chat-input-field';
import { useWebSocket } from '@/app/(dashboard)/agents/hooks/useWebsockets';
import { OpenAIMessage } from '@/app/(dashboard)/agents/types';
import { RootState } from '@/app/state';
import { setConversation } from '@/app/state/playgroundSlice';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { MessageSquare, MessageSquareX, ChevronDown, ChevronUp, Copy } from 'lucide-react';
import React, { useEffect, useCallback, useState } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import { useAtomValue, useSetAtom, useAtom } from 'jotai';
import { selectedAgentAtom, agentInitValuesAtom } from '@/jotai/agents';
import CodeEditor from '@/components/inputs/CodeEditor';
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '@/components/ui/collapsible';
import { ChatWarningMessage } from './components/chat-warning-message';
import { useStoreRecentTestChat } from '@/jotai/recent-test-chats';
import RecentTestChats from './components/recent-test-chats';
import { toast } from 'sonner';

interface ChatWindowHeaderProps {
  onClose: () => void;
  clientId: string | null;
}

const ChatWindowHeader = ({ onClose, clientId }: ChatWindowHeaderProps): JSX.Element => {
  const websocketStatus = useSelector((state: RootState) => state.agents.websocket_status);

  function getColors(): { text: string; dot: string } {
    switch (websocketStatus) {
      case 'connected':
        return {
          text: 'text-emerald-600 dark:text-emerald-500',
          dot: 'bg-emerald-600 dark:bg-emerald-500',
        };
      case 'connecting':
        return {
          text: 'text-amber-600 dark:text-amber-500',
          dot: 'bg-amber-600 dark:bg-amber-500',
        };
      case 'disconnected':
        return {
          text: 'text-secondary',
          dot: 'bg-border',
        };
      default:
        return {
          text: '',
          dot: '',
        };
    }
  }

  const colors = getColors();
  const truncatedClientId =
    clientId && clientId.length > 10 ? `${clientId.substring(0, 10)}...` : clientId;

  return (
    <div className="flex flex-shrink-0 border-b border-border/30 w-full px-4 py-2.5 justify-between items-center">
      <div className="flex items-center gap-2 h-8">
        <MessageSquare className="h-4 w-4 text-primary" />
        <span className="text text-primary">Test Agent</span>
        <div className={`w-1 h-1 rounded-full ${colors.dot}`} />
        <span className={`text-[11px] ${colors.text} capitalize`}>{websocketStatus}</span>
        {clientId && (
          <div
            onClick={() => {
              navigator.clipboard.writeText(clientId);
              toast.success('Chat ID copied to clipboard');
            }}
            className="flex items-center gap-1 hover:text-primary hover:cursor-pointer ml-1 group"
            title="Copy client ID"
          >
            <span className="text-[11px] text-secondary group-hover:text-primary">
              {truncatedClientId}
            </span>
            <Copy className="h-3 w-3 text-secondary group-hover:text-primary" />
          </div>
        )}
      </div>
      <div className="flex items-center h-8 gap-0.5">
        <RecentTestChats />
        {/* End chat button - only shows if the chat is connected */}
        {websocketStatus !== 'disconnected' && (
          <Button
            variant="ghost"
            size="icon"
            onClick={onClose}
            className="h-8 w-8 text-red-600 dark:text-red-400 hover:text-red-700 dark:hover:text-red-300 hover:bg-red-50 dark:hover:bg-red-900/20 ml-2"
            title="End live chat"
            aria-label="End live chat"
          >
            <MessageSquareX className="h-4 w-4" />
          </Button>
        )}
      </div>
    </div>
  );
};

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

interface ChatPreviewProps {
  conversation: OpenAIMessage[];
  chatId: string | null;
  setChatId: React.Dispatch<React.SetStateAction<string | null>>;
}

const ChatPreview = ({ conversation, chatId, setChatId }: ChatPreviewProps) => {
  const { sendMessage, initialize, closeConnection } = useWebSocket();
  const websocketStatus = useSelector((state: RootState) => state.agents.websocket_status);
  const dispatch = useDispatch();
  const selectedAgent = useAtomValue(selectedAgentAtom);
  const storeRecentTestChat = useStoreRecentTestChat();
  const [pendingChatId, setPendingChatId] = useState<{
    client_id: string;
    agent_id: string;
    agent_template_id: string;
    agent_name: string;
  } | null>(null);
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

  async function handleInitialize(initValuesToUse?: Record<string, any>) {
    try {
      // Only close if we're not already disconnected
      if (websocketStatus !== 'disconnected') {
        closeConnection();
        // Wait for the connection to fully close before initializing a new one
        await new Promise((resolve) => setTimeout(resolve, 500));
      }

      // Clear the conversation history
      dispatch(setConversation([]));
      setChatId(null);
      setPendingChatId(null);

      // Use provided init values or default to empty object
      const valuesToUse = initValuesToUse || initValues;

      // Initialize a new connection with an empty conversation
      // Note: initialization_values would need to be passed through initialize options
      // includeTools: true opts in to receive tool-call and tool-response messages so the UI can render them
      const result = await initialize([], {
        initValuesExtra: valuesToUse,
        includeTools: true,
      });

      // Store the client_id temporarily with agent info - will be saved to recent chats only after connection is confirmed
      if (
        result.success &&
        result.client_id &&
        selectedAgent?.id &&
        selectedAgent?.agent_template?.id &&
        selectedAgent?.name
      ) {
        setPendingChatId({
          client_id: result.client_id,
          agent_id: selectedAgent.id,
          agent_template_id: selectedAgent.agent_template.id,
          agent_name: selectedAgent.name,
        });
      }
    } catch (error) {
      console.error('Failed to initialize chat:', error);
    }
  }

  // Store chat ID in recent chats only after WebSocket connection is confirmed
  // Only store if the pending chat ID matches the current agent (prevents storing with wrong agent on switch)
  useEffect(() => {
    if (
      websocketStatus === 'connected' &&
      pendingChatId &&
      !chatId &&
      selectedAgent?.id &&
      selectedAgent?.agent_template?.id &&
      selectedAgent?.name &&
      // Verify the pending chat belongs to the current agent
      pendingChatId.agent_id === selectedAgent.id &&
      pendingChatId.agent_template_id === selectedAgent.agent_template.id
    ) {
      setChatId(pendingChatId.client_id);
      storeRecentTestChat(
        pendingChatId.client_id,
        pendingChatId.agent_id,
        pendingChatId.agent_template_id,
        pendingChatId.agent_name,
      );
      setPendingChatId(null);
    }
  }, [websocketStatus, pendingChatId, chatId, selectedAgent, storeRecentTestChat]);

  // Clear pending chat ID when agent changes to prevent storing with wrong agent
  useEffect(() => {
    if (pendingChatId && selectedAgent?.id && pendingChatId.agent_id !== selectedAgent.id) {
      setPendingChatId(null);
    }
  }, [selectedAgent?.id, pendingChatId]);

  return (
    <div className="flex flex-col w-full flex-1 min-h-0 rounded-2xl">
      {websocketStatus === 'disconnected' ? (
        <div className="flex flex-col flex-1 w-full items-center justify-center">
          <div className="flex flex-col text-center items-center justify-center gap-5 w-full px-4">
            <div className="flex flex-col items-center gap-4">
              <MessageSquare size={48} />
              <div>Test your agent</div>
              <Button
                className="w-24"
                variant="outline"
                onClick={() => handleInitialize(initValues)}
              >
                Test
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
      ) : (
        <div className="flex flex-col w-full flex-1 min-h-0">
          <ChatWarningMessage />
          <div className="flex-1 overflow-y-auto py-2 p-2 min-h-0">
            <MessageList messages={conversation} isLive={true} />
          </div>
          <div className="sticky bottom-0 pt-2 p-2 flex-shrink-0">
            <ChatInputField sendMessage={sendMessage} isHideImageForm={false} />
          </div>
        </div>
      )}
    </div>
  );
};

// Main component
const ChatWindow = () => {
  const dispatch = useDispatch();
  const { closeConnection } = useWebSocket();
  const selectedAgent = useAtomValue(selectedAgentAtom);
  const [chatId, setChatId] = useState<string | null>(null);

  const chatHistory = useSelector((state: RootState) => state.agents.conversation);

  const handleCloseConnection = useCallback(async () => {
    try {
      // First clear the conversation in Redux
      dispatch(setConversation([]));

      // Clear the chat ID
      setChatId(null);

      // Then close the connection
      closeConnection();
    } catch (error) {
      console.error('Failed to end chat:', error);
    }
  }, [dispatch, closeConnection]);

  // Close the chat tester connection when switching agents, and also on unmount
  useEffect(() => {
    return () => {
      handleCloseConnection();
    };
  }, [selectedAgent?.id]);

  return (
    <Card className="h-full border-none rounded-none flex flex-col">
      <ChatWindowHeader onClose={handleCloseConnection} clientId={chatId} />
      <ChatPreview conversation={chatHistory} chatId={chatId} setChatId={setChatId} />
    </Card>
  );
};

export default ChatWindow;
