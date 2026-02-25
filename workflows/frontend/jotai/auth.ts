import { OrgConfigs } from '@/types/auth';
import { atom } from 'jotai';
import { atomWithStorage } from 'jotai/utils';

export interface Org {
  orgId: string;
  orgName: string;
}

// In-memory only
export const activeOrgAtom = atom<Org | null>(null);
export const activeOrgTokenAtom = atom<string | null>(null);

// localStorage
export const activeOrgIndexAtom = atomWithStorage<number>('active-org-index-state', 0);
export const orgConfigsAtom = atomWithStorage<OrgConfigs>('org-configs-state', {
  ticket_mediums: [],
  dashboard_views: [],
  experiments: [],
  experiment_agent_versions: {},
  tickets_table_views: [],
});

// sessionStorage
export const activeOrgIdAtom = atomWithStorage<string | null>('active-org-id-state', null, {
  getItem: (key) => {
    const value = sessionStorage.getItem(key);
    if (!value) return null;
    try {
      return JSON.parse(value);
    } catch (e) {
      return value;
    }
  },
  setItem: (key, value) => {
    sessionStorage.setItem(key, JSON.stringify(value));
  },
  removeItem: (key) => sessionStorage.removeItem(key),
});
