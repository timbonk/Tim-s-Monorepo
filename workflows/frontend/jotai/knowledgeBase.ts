import { KBDocumentsTaskStatus } from '@/app/(dashboard)/knowledge/types';
import { atom } from 'jotai';

export const activeKnowledgeBaseTaskStatusAtom = atom<KBDocumentsTaskStatus>(
  KBDocumentsTaskStatus.COMPLETED,
);
