'use client';

import React, { createContext, useContext, useCallback, useRef, useState, useEffect } from 'react';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom, orgConfigsAtom } from '@/jotai/auth';
import { OpenAIMessage, MessageRole, ContentItem } from '@/app/(dashboard)/agents/types';
import { TicketMedium } from '../types';
import { AGENTS_WEBSOCKET_URL, AGENTS_BACKEND_URL } from '@/config';
import useIsUserInGiga from '@/hooks/auth/useIsGigaEmployee';
import { getToolHandler } from '@/app/lib/atlas/toolRegistry';
import '@/app/lib/atlas/handlers'; // Auto-register all handlers
import { useTeams } from '@/hooks/useTeams';
import { getDefaultStore } from 'jotai';
import { selectedAgentAtom } from '@/jotai/agents';
import { getAuthHeaders } from '@/lib/api-headers';

// Atlas tool names that modify agent configuration
enum AgentModificationTool {
  STR_REPLACE = 'str_replace', // Modifies policy text
  UPDATE_CODE = 'update_code', // Modifies code blocks
  UPDATE_SCHEMA = 'update_schema', // Modifies schemas
}

// Pending agent modification state
interface PendingModification {
  tool: AgentModificationTool;
  hasPolicyChanges: boolean;
}

// Type guard for agent modification tools
const isAgentModificationTool = (toolName: string): toolName is AgentModificationTool => {
  return Object.values(AgentModificationTool).includes(toolName as AgentModificationTool);
};

// Check if tool modifies policies (vs code/schema only)
const isPolicyModificationTool = (tool: AgentModificationTool): boolean => {
  return tool === AgentModificationTool.STR_REPLACE;
};

interface AtlasWebSocketContextValue {
  initialize: (
    ticketMedium: TicketMedium,
    initialMessages?: OpenAIMessage[],
    force?: boolean,
  ) => Promise<boolean>;
  sendMessage: (message: OpenAIMessage) => void;
  closeConnection: () => void;
  isConnected: boolean;
  messages: OpenAIMessage[];
  setMessages: React.Dispatch<React.SetStateAction<OpenAIMessage[]>>;
  isLoading: boolean;
  error: string | null;
  currentTicketMedium: TicketMedium | null;
}

const AtlasWebSocketContext = createContext<AtlasWebSocketContextValue | null>(null);

const toContentArray = (content: OpenAIMessage['content']): ContentItem[] => {
  if (Array.isArray(content)) return content;
  if (typeof content === 'string') return [{ type: 'text', text: content }];
  return [];
};

const mergeAssistantMessages = (
  existingMessage: OpenAIMessage,
  newMessage: OpenAIMessage,
): OpenAIMessage => {
  const content = [
    ...toContentArray(existingMessage.content),
    ...toContentArray(newMessage.content),
  ];

  return {
    ...existingMessage,
    content: content.length > 0 ? content : null,
    sources: [...(existingMessage.sources || []), ...(newMessage.sources || [])],
    final: newMessage.final ?? existingMessage.final,
  };
};

export const AtlasWebSocketProvider = ({ children }: { children: React.ReactNode }) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const orgConfigs = useAtomValue(orgConfigsAtom);
  const isGigaEmployee = useIsUserInGiga();
  const { currentTeam } = useTeams();
  const socketRef = useRef<WebSocket | null>(null);
  const loadingTimeoutRef = useRef<NodeJS.Timeout | null>(null);
  const isConnectedRef = useRef(false);
  const currentTicketMediumRef = useRef<TicketMedium | null>(null);
  const messageQueueRef = useRef<OpenAIMessage[]>([]);
  const messagesRef = useRef<OpenAIMessage[]>([]);
  const isInitializingRef = useRef(false);
  const pendingAgentModificationRef = useRef<PendingModification | null>(null);
  const [isConnected, setIsConnected] = useState(false);
  const [messages, setMessages] = useState<OpenAIMessage[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [currentTicketMedium, setCurrentTicketMedium] = useState<TicketMedium | null>(null);

  /**
   * Detect agent modification tool calls and trigger Agent Canvas refresh
   * Watches for str_replace, update_code, update_schema tool calls
   */
  const handleAgentModificationDetection = useCallback((message: OpenAIMessage) => {
    try {
      const role = message.role;
      const isAssistant = role === MessageRole.ASSISTANT;
      const isTool = role === MessageRole.TOOL;

      // Check for agent modification tool calls in assistant messages
      if (isAssistant && message.tool_calls && message.tool_calls.length > 0) {
        for (const toolCall of message.tool_calls) {
          const toolName = toolCall.function?.name || '';

          if (isAgentModificationTool(toolName)) {
            // Store pending modification with metadata
            pendingAgentModificationRef.current = {
              tool: toolName,
              hasPolicyChanges: isPolicyModificationTool(toolName),
            };
            console.log(`[Atlas] Agent modification pending: ${toolName}`);
            break; // Only track first modification
          }
        }
      }
      // When tool response arrives, trigger Agent Canvas refresh
      else if (isTool && pendingAgentModificationRef.current) {
        const { hasPolicyChanges } = pendingAgentModificationRef.current;

        // Clear pending state before dispatching event
        pendingAgentModificationRef.current = null;

        // Get current agent ID from global store (works outside React)
        const store = getDefaultStore();
        const selectedAgent = store.get(selectedAgentAtom);

        if (selectedAgent?.id) {
          console.log(`[Atlas] Triggering agent refresh - hasPolicyChanges: ${hasPolicyChanges}`);

          // Notify Agent Canvas to refresh agent data
          document.dispatchEvent(
            new CustomEvent('refreshAgent', {
              detail: {
                agentId: selectedAgent.id,
                hasPolicyChanges,
              },
            }),
          );
        }
      }
    } catch (error) {
      console.error('[Atlas] Error detecting agent modifications:', error);
    }
  }, []);

  const initialize = useCallback(
    async (
      ticketMedium: TicketMedium,
      initialMessages: OpenAIMessage[] = [],
      force: boolean = false,
    ): Promise<boolean> => {
      if (!orgConfigs?.atlas_template_id) {
        console.error('Atlas template ID not configured for this organization');
        return false;
      }

      if (!accessToken) {
        console.error('No access token available');
        return false;
      }

      // If a connection attempt is in-flight for the same medium, avoid starting another one.
      // This prevents race conditions that can create two sessions and duplicate the welcome message.
      // Check this even when force=true to prevent rapid "New Chat" clicks from creating duplicate connections
      if (isInitializingRef.current && currentTicketMediumRef.current === ticketMedium) {
        console.log(
          'Atlas connection already initializing for this medium; skipping duplicate init',
        );
        return false;
      }

      // If already connected to the same medium and not forcing re-initialization, don't reconnect
      if (
        !force &&
        socketRef.current &&
        isConnectedRef.current &&
        currentTicketMediumRef.current === ticketMedium
      ) {
        console.log('Already connected to Atlas for this medium');
        return true;
      }

      // If a connection attempt is in-flight for the same medium, avoid starting another one.
      // This prevents race conditions that can create two sessions and duplicate the welcome message.
      if (
        !force &&
        socketRef.current &&
        !isConnectedRef.current &&
        currentTicketMediumRef.current === ticketMedium
      ) {
        console.log(
          'Atlas connection already initializing for this medium; skipping duplicate init',
        );
        return true;
      }

      // Set initialization lock to prevent concurrent initialization attempts
      isInitializingRef.current = true;

      // Clear messages - they'll be replaced by new session or initial messages
      setMessages([]);

      // Clear any queued messages from previous session
      messageQueueRef.current = [];

      // Close existing connection and clean up handlers
      if (socketRef.current) {
        socketRef.current.onopen = null;
        socketRef.current.onclose = null;
        socketRef.current.onerror = null;
        socketRef.current.onmessage = null;
        socketRef.current.close();
        socketRef.current = null;

        setIsConnected(false);
        setIsLoading(false);
      }

      try {
        setIsLoading(true);
        setCurrentTicketMedium(ticketMedium);
        currentTicketMediumRef.current = ticketMedium;

        // Step 1: Initialize session with Atlas template
        const initResponse = await fetch(`${AGENTS_BACKEND_URL}/chat/initialize`, {
          method: 'POST',
          headers: getAuthHeaders({ accessToken: accessToken }),
          body: JSON.stringify({
            agent_template_id: orgConfigs.atlas_template_id,
            initialization_values: {
              ticket_medium: ticketMedium,
              ...(currentTeam?.id && { team_id: currentTeam.id }),
            },
            initial_conversation_history: initialMessages,
          }),
        });

        if (!initResponse.ok) {
          const errorText = await initResponse.text();
          console.error('Failed to initialize Atlas session:', errorText);
          setIsLoading(false);
          isInitializingRef.current = false;
          return false;
        }

        const { client_id, auth_token } = await initResponse.json();

        // Step 2: Establish WebSocket connection
        const wsUrl = new URL(`${AGENTS_WEBSOCKET_URL}/${client_id}`);
        wsUrl.searchParams.append('token', auth_token);

        if (isGigaEmployee) {
          wsUrl.searchParams.append('include_tools', 'true');
          wsUrl.searchParams.append('include_variable_store', 'true');
        }

        socketRef.current = new WebSocket(wsUrl.toString());

        return new Promise((resolve) => {
          socketRef.current!.onopen = () => {
            console.log('Atlas WebSocket connected');
            setIsConnected(true);
            setIsLoading(false);
            isInitializingRef.current = false;

            // Flush queued messages
            if (messageQueueRef.current.length > 0) {
              console.log(`Flushing ${messageQueueRef.current.length} queued messages`);
              messageQueueRef.current.forEach((queuedMessage) => {
                try {
                  socketRef.current?.send(
                    JSON.stringify({
                      type: 'message',
                      data: queuedMessage,
                    }),
                  );
                } catch (err) {
                  console.error('Error sending queued message:', err);
                }
              });
              messageQueueRef.current = [];
            }

            resolve(true);
          };

          socketRef.current!.onerror = (error) => {
            console.error('Atlas WebSocket error:', error);
            setIsConnected(false);
            setIsLoading(false);
            isInitializingRef.current = false;
            resolve(false);
          };

          const handleClientSideToolCall = async (payload: any) => {
            const toolCallId = payload?.tool_call_id;
            const toolName = payload?.tool_name;
            const toolArgs = payload?.arguments || {};
            let assistantMessage = '';
            let storeUpdates: Record<string, any> = {};
            let success = false;

            try {
              // Try to get a registered handler
              const handler = getToolHandler(toolName);
              if (handler) {
                // Parse arguments
                let parsedArgs;
                try {
                  parsedArgs = typeof toolArgs === 'string' ? JSON.parse(toolArgs) : toolArgs;
                } catch (e) {
                  throw new Error(
                    `Invalid arguments format: ${e instanceof Error ? e.message : String(e)}`,
                  );
                }

                // Execute handler
                const result = await handler(
                  {
                    toolName,
                    toolCallId,
                    response: parsedArgs,
                  },
                  {
                    ticketMedium: currentTicketMediumRef.current || undefined,
                    messages: messagesRef.current,
                  },
                );

                // Handler can return data or just perform side effects
                assistantMessage = result?.assistantMessage || `Successfully executed ${toolName}`;
                storeUpdates = result?.storeUpdates || {};
                success = true;
              } else {
                assistantMessage = `Unknown client-side tool: ${toolName || '(missing)'}`;
                success = false;
              }
            } catch (e: any) {
              assistantMessage = `Error handling client tool: ${e?.message || String(e)}`;
              success = false;
            }

            try {
              socketRef.current?.send(
                JSON.stringify({
                  type: 'client_side_tool_response',
                  tool_call_id: toolCallId,
                  assistant_message: assistantMessage,
                  store_updates: storeUpdates,
                  success,
                  logs: [],
                }),
              );
            } catch (e) {
              // no-op
            }
          };

          socketRef.current!.onmessage = (event) => {
            try {
              const raw = JSON.parse(event.data);

              if (raw?.type === 'client_side_tool_call') {
                handleClientSideToolCall(raw);
                return;
              }

              const message: OpenAIMessage = raw;

              setMessages((prev) => {
                const lastMessage = prev[prev.length - 1];

                // Check if we should merge:
                // 1. Last message exists
                // 2. Last message is from assistant
                // 3. New message is from assistant
                // 4. Neither message has tool_calls (tool calls should be separate)
                //    Note: Check for undefined/null OR empty array ([] is truthy in JS)
                const shouldMerge =
                  lastMessage &&
                  lastMessage.role === MessageRole.ASSISTANT &&
                  message.role === MessageRole.ASSISTANT &&
                  !lastMessage.tool_calls?.length &&
                  !message.tool_calls?.length;

                if (shouldMerge) {
                  // Merge with the last message
                  const mergedMessage = mergeAssistantMessages(lastMessage, message);
                  return [...prev.slice(0, -1), mergedMessage];
                } else {
                  // Add as a new message
                  return [...prev, message];
                }
              });

              // Detect agent-modifying tool calls and trigger Agent Canvas refresh
              handleAgentModificationDetection(message);

              if (loadingTimeoutRef.current) {
                clearTimeout(loadingTimeoutRef.current);
              }

              setIsLoading(false);
            } catch (error) {
              console.error('Error parsing WebSocket message:', error);
              setIsLoading(false);
            }
          };

          socketRef.current!.onclose = (event) => {
            console.log('Atlas WebSocket closed', event.code, event.reason);
            setIsConnected(false);
            setIsLoading(false);
            isInitializingRef.current = false;

            // Clear any pending modifications
            pendingAgentModificationRef.current = null;

            if (event.code !== 1000) {
              console.error('Unexpected WebSocket close:', event.code, event.reason);
            }
          };
        });
      } catch (error) {
        console.error('Error initializing Atlas:', error);
        setIsLoading(false);
        isInitializingRef.current = false;
        return false;
      }
    },
    [accessToken, orgConfigs, isGigaEmployee, currentTeam?.id],
  );

  // Sync state to refs to avoid stale closures
  useEffect(() => {
    isConnectedRef.current = isConnected;
  }, [isConnected]);
  useEffect(() => {
    currentTicketMediumRef.current = currentTicketMedium;
  }, [currentTicketMedium]);
  useEffect(() => {
    messagesRef.current = messages;
  }, [messages]);

  const sendMessage = useCallback(
    (message: OpenAIMessage) => {
      setError(null);

      // Add message to UI immediately
      setMessages((prev) => [...prev, message]);
      setIsLoading(true);

      if (!socketRef.current || !isConnected) {
        // Queue message for sending once connected
        console.log('WebSocket not connected, queuing message');
        messageQueueRef.current.push(message);
        return;
      }

      try {
        socketRef.current.send(
          JSON.stringify({
            type: 'message',
            data: message,
          }),
        );
      } catch (err) {
        const errorMsg = `Failed to send message: ${err instanceof Error ? err.message : String(err)}`;
        console.error(errorMsg, err);

        setMessages((prev) => prev.filter((m) => m !== message));
        setIsLoading(false);
        setError(errorMsg);
      }
    },
    [isConnected],
  );

  const closeConnection = useCallback(() => {
    if (socketRef.current) {
      socketRef.current.close();
      socketRef.current = null;
      setIsConnected(false);
      setMessages([]);
      setIsLoading(false);
      setError(null);
      setCurrentTicketMedium(null);
      currentTicketMediumRef.current = null;
    }
    if (loadingTimeoutRef.current) {
      clearTimeout(loadingTimeoutRef.current);
      loadingTimeoutRef.current = null;
    }
    // Clear any pending modifications
    pendingAgentModificationRef.current = null;
  }, []);

  // Cleanup on unmount (when user leaves the dashboard entirely)
  useEffect(() => {
    return () => {
      if (socketRef.current) {
        socketRef.current.close();
        socketRef.current = null;
      }
      if (loadingTimeoutRef.current) {
        clearTimeout(loadingTimeoutRef.current);
      }
      // Clear any pending modifications
      pendingAgentModificationRef.current = null;
    };
  }, []);

  const value: AtlasWebSocketContextValue = {
    initialize,
    sendMessage,
    closeConnection,
    isConnected,
    messages,
    setMessages,
    isLoading,
    error,
    currentTicketMedium,
  };

  return <AtlasWebSocketContext.Provider value={value}>{children}</AtlasWebSocketContext.Provider>;
};

export const useAtlasWebSocketContext = () => {
  const context = useContext(AtlasWebSocketContext);
  if (!context) {
    throw new Error('useAtlasWebSocketContext must be used within AtlasWebSocketProvider');
  }
  return context;
};
