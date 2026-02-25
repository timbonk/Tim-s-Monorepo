import { useAuthInfo } from '@propelauth/react';
import useIsUserInGiga from './useIsGigaEmployee';

/**
 * Hook to get the users full name
 * @param isUnmaskGigaName - Optional parameter to show actual name for Giga employees
 * @returns string of the users full name
 */
export const useGetFullName = (isUnmaskGigaName?: boolean): string => {
  const { userClass } = useAuthInfo();
  const isInGiga = useIsUserInGiga();

  let fullName = '';
  if (isInGiga && !isUnmaskGigaName) {
    fullName = 'System update';
  } else {
    const firstName = userClass?.firstName ?? '';
    const lastName = userClass?.lastName ?? '';
    fullName = `${firstName}${firstName !== '' ? ' ' : ''}${lastName}`;
  }

  return fullName;
};

export default useGetFullName;
