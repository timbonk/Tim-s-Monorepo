import { activeOrgAtom } from '@/jotai/auth';
import { AuthRole } from '@/types/auth';
import { useAuthInfo } from '@propelauth/react';
import { useAtomValue } from 'jotai';

/**
 * Hook to check if the current user has exactly the MEMBER role in the active organization
 * @returns boolean indicating if the user has the MEMBER role
 */
const useIsMemberRole = (): boolean => {
  const { userClass } = useAuthInfo();
  const activeOrg = useAtomValue(activeOrgAtom);

  if (userClass && activeOrg?.orgId) {
    // Check if user has MEMBER role but not any higher role
    const isMember = userClass.isRole(activeOrg.orgId, AuthRole.MEMBER);
    const isHigherRole = userClass.isAtLeastRole(activeOrg.orgId, AuthRole.ADMIN);
    return isMember && !isHigherRole;
  }

  return false;
};

export default useIsMemberRole;
