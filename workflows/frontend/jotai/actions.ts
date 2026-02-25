import { atom } from 'jotai';
import { LLMAction } from '../app/(dashboard)/actions/types'; // You'll need to define this type
import { ACTION_ID_PREFIX } from '@/utils/constants';
import { v4 as uuidv4 } from 'uuid';

const defaultAction: LLMAction = {
  id: `${ACTION_ID_PREFIX}${uuidv4()}`,
  name: '',
  description: '',
  method: 'GET',
  url: '',
  headers: [],
  is_available_to_llm: false,
  input_schema: { type: 'object', properties: {} },
  status: 'DRAFT',
  created_at: Date.now(),
  updated_at: Date.now(),
  team: undefined,
};

// Atom for selected action
export const initialSelectedActionAtom = atom<LLMAction>(defaultAction);
export const selectedActionAtom = atom<LLMAction>(defaultAction);

// Atom for test state
export const actionTestStateAtom = atom<{
  lastTestedConfig: string;
  wasSuccessful: boolean;
}>({
  lastTestedConfig: '',
  wasSuccessful: false,
});
