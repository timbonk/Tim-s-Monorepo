import { activeOrgAtom } from '@/jotai/auth';
import { AuthRole } from '@/types/auth';
import { useAuthInfo } from '@propelauth/react';
import { useAtomValue } from 'jotai';

/**
 * Hook to check if the current user has at least the specified role in the active organization
 * @param role The minimum role required
 * @returns boolean indicating if the user has at least the specified role
 */
export const useIsLeastRole = (role: AuthRole): boolean => {
  const { userClass } = useAuthInfo();
  const activeOrg = useAtomValue(activeOrgAtom);

  if (userClass && activeOrg?.orgId) {
    return userClass.isAtLeastRole(activeOrg.orgId, role);
  }

  return false;
};

export default useIsLeastRole;
