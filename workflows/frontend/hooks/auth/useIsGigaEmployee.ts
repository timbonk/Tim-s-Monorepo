import { isDevModeAtom } from '@/jotai/agents';
import { useAuthInfo } from '@propelauth/react';
import { useSetAtom } from 'jotai';

/**
 * Hook to check if the current user is in a Giga org
 * @returns boolean indicating if the user belongs to the Giga organization
 */
export const useIsUserInGiga = (): boolean => {
  const { userClass, loading } = useAuthInfo();
  const setIsDevMode = useSetAtom(isDevModeAtom);

  const orgs = userClass?.getOrgs();
  const orgIsGiga = orgs?.some((org) => org.orgName === 'Giga' || org.orgName === 'GigaML');

  // Only disable dev mode if we're sure the user is not in Giga
  // Don't change it during authentication loading
  if (!loading && userClass && !orgIsGiga) {
    setIsDevMode(false);
  }

  return orgIsGiga || false;
};

export default useIsUserInGiga;
