import { DEFAULT_QA_TICKET_FILTER } from '@/app/(dashboard)/qa/constants';
import { QATicketFilters } from '@/app/(dashboard)/qa/types';
import { AgentNameOption } from '@/app/(dashboard)/tickets/types';
import { GlobalTicketFilter } from '@/app/(dashboard)/dashboard/types';
import { atom } from 'jotai';
import { QAFlagType } from '@/app/(dashboard)/qa-view/constants';
import { QAViewTab } from '@/lib/urlParams/qaViewUrlParams';

// QA ticket filter atom (for Manual QA page)
export const qaTicketFilterAtom = atom<QATicketFilters>(DEFAULT_QA_TICKET_FILTER);

// QA View-specific filter type (extends GlobalTicketFilter but all fields optional)
export interface QAViewFilter extends Partial<GlobalTicketFilter> {
  agents?: AgentNameOption[];
}

// QA View filter atom (for QA View dashboard page)
export const qaViewFilterAtom = atom<QAViewFilter>({
  agents: undefined,
});

// QA View tab state atom
export const qaViewTabAtom = atom<QAViewTab>(QAViewTab.OVERVIEW);

// QA View drilldown flag atom
export const qaViewDrilldownFlagAtom = atom<QAFlagType | null>(null);
