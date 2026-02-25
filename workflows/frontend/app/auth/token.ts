import {
  activeOrgTokenAtom,
  activeOrgIdAtom,
  activeOrgIndexAtom,
  activeOrgAtom,
} from '@/jotai/auth';
import { getDefaultStore } from 'jotai';
import { useAuthInfo, type OrgHelper } from '@propelauth/react';
import type { Tokens } from '@propelauth/react/dist/types/AuthContext';

const store = getDefaultStore();

export const getAccessToken = async (tokens: Tokens, orgHelper: OrgHelper): Promise<string> => {
  // Try getting token memory first
  const token = store.get(activeOrgTokenAtom);
  if (token) return token;

  try {
    // Try getting token using stored orgId from sessionStorage
    const orgId = sessionStorage.getItem('active-org-id-state');
    if (orgId) {
      const token = await tokens.getAccessTokenForOrg(orgId);
      store.set(activeOrgTokenAtom, token.accessToken);
      return token.accessToken;
    }

    // Try getting org using stored index from localStorage
    const storedIndex = localStorage.getItem('active-org-index-state');
    const index = storedIndex ? parseInt(storedIndex) : 0;
    const orgs = orgHelper.getOrgs();

    if (orgs[index]) {
      const token = await tokens.getAccessTokenForOrg(orgs[index].orgId);
      store.set(activeOrgAtom, orgs[index]);
      store.set(activeOrgIdAtom, orgs[index].orgId);
      store.set(activeOrgTokenAtom, token.accessToken);
      return token.accessToken;
    }

    // Last resort - try first available org
    if (orgs[0]) {
      const token = await tokens.getAccessTokenForOrg(orgs[0].orgId);
      store.set(activeOrgAtom, orgs[0]);
      store.set(activeOrgIdAtom, orgs[0].orgId);
      store.set(activeOrgIndexAtom, 0);
      store.set(activeOrgTokenAtom, token.accessToken);
      return token.accessToken;
    }
  } catch (error) {
    console.error('Token retrieval error:', error);
  }

  return '';
};

// Create a context hook for tokens and orgHelper
export const useTokens = () => {
  const { tokens, orgHelper } = useAuthInfo();
  return { tokens, orgHelper };
};
