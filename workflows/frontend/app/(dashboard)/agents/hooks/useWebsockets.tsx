import { OpenAIMessage, ConversationState } from '@/app/(dashboard)/agents/types';
import { RootState, store } from '@/app/state';
import {
  setConversation,
  setConversationState,
  setWebSocketStatus,
} from '@/app/state/playgroundSlice';
import { AGENTS_WEBSOCKET_URL, AGENTS_BACKEND_URL } from '@/config';
import { useEffect, useRef, useCallback } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import { toast } from 'sonner';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { selectedAgentAtom } from '@/jotai/agents';
import { getAuthHeaders } from '@/lib/api-headers';

type WebSocketInitOptions = {
  agentIdOverride?: string;
  agentTemplateIdOverride?: string;
  initValuesExtra?: Record<string, any>;
  onMessage?: (msg: OpenAIMessage) => void;
  // When true, do not write messages to Redux conversation
  skipReduxUpdates?: boolean;
  onClose?: (event: CloseEvent) => void;
  // Opt-in to receive tool-call and tool-response messages over WS
  includeTools?: boolean;
};

/**
 * WebSocket hook that supports multiple independent connections.
 * @param connectionKey - Optional unique identifier for this connection (e.g., 'chat', 'atlas')
 *                        If not provided, uses 'default'. This allows multiple components to use
 *                        the same hook without interfering with each other's connections.
 */
export const useWebSocket = (connectionKey: string = 'default') => {
  const selectedAgent = useAtomValue(selectedAgentAtom);
  const initialization_values = useSelector(
    (state: RootState) => state.agents.initialization_values,
  );
  const dispatch = useDispatch();
  const messages = useSelector((state: RootState) => state.agents.conversation);

  // for private agents, we need access token
  const accessToken = useAtomValue(activeOrgTokenAtom);

  // Use a Map to maintain separate connections for different keys
  const socketsMapRef = useRef<Map<string, WebSocket | null>>(new Map());
  const optionsMapRef = useRef<Map<string, WebSocketInitOptions | null>>(new Map());

  // Helper to get the socket for this connection
  const getSocket = useCallback(() => {
    return socketsMapRef.current.get(connectionKey) ?? null;
  }, [connectionKey]);

  const setSocket = useCallback(
    (socket: WebSocket | null) => {
      socketsMapRef.current.set(connectionKey, socket);
    },
    [connectionKey],
  );

  const getOptions = useCallback(() => {
    return optionsMapRef.current.get(connectionKey) ?? null;
  }, [connectionKey]);

  const setOptions = useCallback(
    (options: WebSocketInitOptions | null) => {
      optionsMapRef.current.set(connectionKey, options);
    },
    [connectionKey],
  );
  const initialize = useCallback(
    async (
      initial_conversation_history: OpenAIMessage[],
      options?: WebSocketInitOptions,
    ): Promise<{ success: boolean; client_id?: string }> => {
      // Close existing connection if any
      const existingSocket = getSocket();
      if (existingSocket) {
        existingSocket.close();
      }

      // Create new client ID and URLs
      const initializationURL = `${AGENTS_BACKEND_URL}/chat/initialize`;

      try {
        // First, initialize client and validate config
        // Persist options for later handlers
        setOptions(options ?? null);

        // Merge initialization values with any extras
        const mergedInitValues = {
          ...(initialization_values || {}),
          ...(options?.initValuesExtra || {}),
        };

        // Build request body - only send one of agent_id or agent_template_id
        const body: any = {
          initialization_values: mergedInitValues,
          initial_conversation_history: initial_conversation_history,
        };

        if (options?.agentTemplateIdOverride) {
          body.agent_template_id = options.agentTemplateIdOverride;
        } else {
          body.agent_id = options?.agentIdOverride || selectedAgent?.id || '';
        }

        const response = await fetch(initializationURL, {
          method: 'POST',
          headers: getAuthHeaders({ accessToken: accessToken }),
          body: JSON.stringify(body),
        });

        if (!response.ok) {
          toast.error(`Initialization failed: ${response.statusText}`);
          return { success: false };
        }

        const { client_id, auth_token } = await response.json();

        // Then establish WebSocket connection with auth token
        const wsUrl = new URL(`${AGENTS_WEBSOCKET_URL}/${client_id}`);
        wsUrl.searchParams.append('token', auth_token);
        const currentOptions = getOptions();
        if (currentOptions?.includeTools) {
          wsUrl.searchParams.append('include_tools', 'true');
        }
        const newSocket = new WebSocket(wsUrl.toString());
        setSocket(newSocket);

        // Only update Redux status if not skipping Redux updates
        if (!currentOptions?.skipReduxUpdates) {
          dispatch(setWebSocketStatus({ status: 'connecting' }));
        }

        // Update status when connection is established
        newSocket.onopen = () => {
          const opts = getOptions();
          if (!opts?.skipReduxUpdates) {
            dispatch(setWebSocketStatus({ status: 'connected' }));
          }
        };

        // Update status when connection is closed
        newSocket.onclose = (event) => {
          const opts = getOptions();
          if (!opts?.skipReduxUpdates) {
            dispatch(setWebSocketStatus({ status: 'disconnected' }));
          }
          // Handle unauthorized error
          if (event.code === 4001) {
            toast.error('Unauthorized: Invalid authentication token');
          }
          try {
            opts?.onClose?.(event as CloseEvent);
          } catch (e) {
            // no-op
          }
        };

        // Update chat history when new message is received
        newSocket.onmessage = (event: MessageEvent) => {
          const message = JSON.parse(event.data);

          const state = store.getState() as unknown as RootState;
          const currentMessages = state.agents.conversation;
          const opts = getOptions();

          // Invoke optional callback for local handlers (e.g., Atlas sidebar)
          try {
            opts?.onMessage?.(message);
          } catch (e) {
            // no-op
          }

          // Update Redux conversation unless explicitly disabled
          if (!opts?.skipReduxUpdates) {
            dispatch(setConversation([...currentMessages, message]));
          }

          // Handle chat ended state
          if (message.role === 'end_chat' || message.role === 'transfer') {
            if (!opts?.skipReduxUpdates) {
              dispatch(
                setConversationState({
                  state: ConversationState.CHAT_ENDED,
                }),
              );
            }
          }
        };

        // Return success with client_id
        return { success: true, client_id };
      } catch (error) {
        const opts = getOptions();
        if (!opts?.skipReduxUpdates) {
          dispatch(setWebSocketStatus({ status: 'disconnected' }));
          dispatch(
            setConversation([
              ...messages,
              {
                role: 'end_chat',
                content: 'Error: Could not process message',
              },
            ]),
          );
        }
        return { success: false };
      }
    },
    [
      messages,
      dispatch,
      initialization_values,
      selectedAgent?.id,
      accessToken,
      getSocket,
      setSocket,
      getOptions,
      setOptions,
    ],
  );

  const resetConnection = useCallback(async (): Promise<boolean> => {
    try {
      // Close the existing connection if it exists
      const socket = getSocket();
      if (socket) {
        socket.close();
        setSocket(null);
      }

      const messages: OpenAIMessage[] = [];
      const opts = getOptions();

      // Clear existing conversation unless this is a local-only session
      if (!opts?.skipReduxUpdates) {
        dispatch(setConversation(messages));
      }

      // Wait for 500ms before initializing a new connection
      await new Promise((resolve) => setTimeout(resolve, 500));

      // Initialize a new connection with previous options if present
      const result = await initialize(messages, opts || undefined);
      return result.success;
    } catch (error) {
      console.error('Error resetting connection:', error);
      const opts = getOptions();
      if (!opts?.skipReduxUpdates) {
        dispatch(setWebSocketStatus({ status: 'disconnected' }));
      }
      return false;
    }
  }, [initialize, dispatch, getSocket, setSocket, getOptions]);

  // Add a new function to just close the connection without reconnecting
  const closeConnection = useCallback(() => {
    // Close the existing connection if it exists
    const socket = getSocket();
    if (socket) {
      socket.close();
      setSocket(null);
    }

    // Clear existing conversation and set status unless this is a local-only session
    const opts = getOptions();
    if (!opts?.skipReduxUpdates) {
      dispatch(setWebSocketStatus({ status: 'disconnected' }));
      dispatch(setConversation([]));
    }
  }, [dispatch, getSocket, setSocket, getOptions]);

  // Cleanup function to close socket when component unmounts
  useEffect(() => {
    return () => {
      const socket = getSocket();
      if (socket) {
        socket.close();
      }
    };
  }, [getSocket]);

  async function sendMessage(message: OpenAIMessage) {
    let socket = getSocket();
    if (socket === null) {
      //TODO: maybe this is not the best way to do this
      const result = await initialize(messages);
      if (!result.success) {
        throw new Error('Failed to initialize WebSocket');
      }
      // Add 500ms delay after initialization to ensure the connection is ready
      await new Promise((resolve) => setTimeout(resolve, 500));
      socket = getSocket();
    }

    if (socket?.readyState === WebSocket.OPEN) {
      try {
        const opts = getOptions();
        // Update chat history in Redux unless disabled; otherwise, echo to local handler
        if (!opts?.skipReduxUpdates) {
          const newChatHistory: OpenAIMessage[] = [...messages, message];
          dispatch(setConversation(newChatHistory));
        } else {
          opts?.onMessage?.(message);
        }

        // Send only the new message
        socket.send(
          JSON.stringify({
            type: 'message',
            data: message,
          }),
        );
      } catch (error) {
        console.error('Error creating message:', error);
        const opts = getOptions();
        if (!opts?.skipReduxUpdates) {
          dispatch(
            setConversation([
              ...messages,
              {
                role: 'info',
                content: `Error: ${
                  error instanceof Error ? error.message : 'Failed to create message'
                }`,
              },
            ]),
          );
        }
      }
    } else {
      const opts = getOptions();
      if (!opts?.skipReduxUpdates) {
        dispatch(
          setConversation([
            ...messages,
            {
              role: 'info',
              content: 'Error: Connection lost. Please refresh try again.',
            },
          ]),
        );
      }
    }
  }
  return { initialize, sendMessage, resetConnection, closeConnection };
};
