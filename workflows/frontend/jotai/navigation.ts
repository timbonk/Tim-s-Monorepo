import { atom, useSetAtom } from 'jotai';
import { atomWithStorage } from 'jotai/utils';
import { APP_ROUTES } from '@/app/routes';
import { usePathname, useSearchParams } from 'next/navigation';
import React from 'react';

export const isSidebarShrunkAtom = atom(false);

export const sidebarBackStateStorageAtom = atomWithStorage(
  'sidebarBackState',
  APP_ROUTES.AGENTS.ROOT as string,
);

export const useSetSidebarBackState = () => {
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const setSideBackState = useSetAtom(sidebarBackStateStorageAtom);

  const setSidebarBackState = React.useCallback(() => {
    setSideBackState(`${pathname}${searchParams ? `?${searchParams.toString()}` : ''}`);
  }, [pathname, searchParams, setSideBackState]);
  return setSidebarBackState;
};
