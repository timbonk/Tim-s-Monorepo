import { LLMAction, ActionTab } from '@/app/(dashboard)/actions/types';
import { createSlice, PayloadAction } from '@reduxjs/toolkit';

export interface ActionState {
  all_actions: LLMAction[];
  selected_action: LLMAction | null;

  // Tab state
  actionTab: ActionTab;

  //extra stuff to run the action later on
}

const initialState: ActionState = {
  all_actions: [],
  selected_action: null,
  actionTab: ActionTab.ABOUT,
};

const actionSlice = createSlice({
  name: 'action',
  initialState: initialState,
  reducers: {
    setAllActions: (state, action: PayloadAction<LLMAction[]>) => {
      state.all_actions = action.payload;
    },
    setSelectedAction: (state, action: PayloadAction<LLMAction | null>) => {
      state.selected_action = action.payload;
    },
    setSelectedActionTab: (state, action: PayloadAction<ActionTab>) => {
      state.actionTab = action.payload;
    },
  },
});

export const { setAllActions, setSelectedAction, setSelectedActionTab } = actionSlice.actions;
export default actionSlice.reducer;
