import { createSlice, PayloadAction } from '@reduxjs/toolkit';
import { KnowledgeBase } from '../(dashboard)/knowledge/types';

export interface KnowledgeBaseState {
  knowledge_bases: KnowledgeBase[];
}

const initialState: KnowledgeBaseState = {
  knowledge_bases: [],
};

export const knowledgeBaseSlice = createSlice({
  name: 'knowledge_base',
  initialState: initialState,
  reducers: {
    setKnowledgeBases: (state, action: PayloadAction<{ knowledgeBases: KnowledgeBase[] }>) => {
      const knowledgeBases = action.payload.knowledgeBases;
      state.knowledge_bases = knowledgeBases.sort((a, b) => b.updated_at - a.updated_at);
    },
    removeKnowledgeBase: (state, action: PayloadAction<{ id: string }>) => {
      state.knowledge_bases = state.knowledge_bases.filter((kb) => kb.id !== action.payload.id);
    },
  },
});

export const { setKnowledgeBases, removeKnowledgeBase } = knowledgeBaseSlice.actions;
export default knowledgeBaseSlice.reducer;
