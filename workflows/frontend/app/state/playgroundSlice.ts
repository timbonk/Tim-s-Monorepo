import {
  ConversationState,
  OpenAIMessage,
  WebSocketStatus,
  Agent,
  ChatWidgetProps,
  AgentTemplate,
} from '@/app/(dashboard)/agents/types';
import { createSlice, PayloadAction } from '@reduxjs/toolkit';

export interface PlaygroundState {
  selected_agent: Agent | null;

  // Chat UI
  conversation: OpenAIMessage[];
  websocket_status: WebSocketStatus;
  conversation_state: ConversationState | null;

  // Variable store initialized values
  initialization_values: Record<string, any>;

  // Chat widget
  chat_widget: ChatWidgetProps;

  // reasoning agents available
  reasoning_agents_available: AgentTemplate[];
}

const initialState: PlaygroundState = {
  selected_agent: null,

  // Chat UI
  conversation: [],
  websocket_status: 'disconnected',
  conversation_state: null,

  // Variable store initialized values
  initialization_values: {},

  // Initial chat widget
  chat_widget: {
    position: 'bottom-right',
    company_name: 'Apollo',
    primary_color: '#000000',
    text_color: '#ffffff',
    welcome_message: 'Welcome to the Apollo! How can I help you?',
    org_id: '8e403eb5-033d-4519-9310-40fafa529e8e',
    agent_id: 'agent_b4bb1608-52ac-4704-9adf-3e35967ace99',
  },

  // reasoning agents available
  reasoning_agents_available: [],
};

export const playgroundSlice = createSlice({
  name: 'agents',
  initialState: initialState,
  reducers: {
    setSelectedAgent: (state, action: PayloadAction<{ agent: Agent }>) => {
      state.selected_agent = action.payload.agent;
    },
    updateSelectedAgent: (state, action: PayloadAction<{ agent: Partial<Agent> }>) => {
      // Cannot update selected agent if it is not set
      if (!state.selected_agent) return;

      state.selected_agent = {
        ...state.selected_agent,
        ...action.payload.agent,
      };
    },
    setWebSocketStatus: (state, action: PayloadAction<{ status: WebSocketStatus }>) => {
      state.websocket_status = action.payload.status;
    },
    setConversationState: (state, action: PayloadAction<{ state: ConversationState | null }>) => {
      state.conversation_state = action.payload.state;
    },
    setConversation: (state, action: PayloadAction<OpenAIMessage[]>) => {
      state.conversation = action.payload;
    },
    setInitializationValues: (state, action: PayloadAction<{ values: Record<string, any> }>) => {
      state.initialization_values = action.payload.values;
    },
    setChatWidget: (state, action: PayloadAction<{ chat_widget: Partial<ChatWidgetProps> }>) => {
      state.chat_widget = {
        ...state.chat_widget,
        ...action.payload.chat_widget,
      };
    },
    setReasoningAgentsAvailable: (state, action: PayloadAction<{ agents: AgentTemplate[] }>) => {
      state.reasoning_agents_available = action.payload.agents;
    },
  },
});

export const {
  setSelectedAgent,
  updateSelectedAgent,
  setWebSocketStatus,
  setConversation,
  setConversationState,
  setInitializationValues,
  setReasoningAgentsAvailable,
} = playgroundSlice.actions;
export default playgroundSlice.reducer;
