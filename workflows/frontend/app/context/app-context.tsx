'use client';

import React, { createRef, useCallback, useEffect, useState } from 'react';
import { createContext, useContext } from 'use-context-selector';
import type { FC, ReactNode } from 'react';
import { Theme } from '../types/app';
import { UserProfileResponse } from '../common';

export type AppContextValue = {
  theme: Theme;
  resolvedTheme: Theme.light;
  setTheme: (theme: Theme) => void;
  pageContainerRef: React.RefObject<HTMLDivElement>;
  userProfile: UserProfileResponse | null;
};

const AppContext = createContext<AppContextValue>({
  theme: Theme.light,
  resolvedTheme: Theme.light,
  setTheme: () => {},
  pageContainerRef: createRef(),
  userProfile: {
    id: '',
    name: '',
    email: '',
    avatar: '',
    is_password_set: false,
  },
});

export type AppContextProviderProps = {
  children: ReactNode;
};

const forceLightMode = () => {
  const root = globalThis.document?.documentElement;
  if (root) {
    root.setAttribute('data-theme', 'light');
    root.classList.remove('dark');
  }
};

export const AppContextProvider: FC<AppContextProviderProps> = ({ children }) => {
  const pageContainerRef = React.useRef<HTMLDivElement>(null);
  const [userProfile, setUserProfile] = useState<UserProfileResponse>();

  useEffect(() => {
    forceLightMode();
    globalThis.localStorage?.removeItem('giga-theme');
  }, []);

  const setTheme = useCallback((_theme: Theme) => {
    forceLightMode();
  }, []);

  return (
    <AppContext.Provider
      value={{
        theme: Theme.light,
        resolvedTheme: Theme.light,
        setTheme,
        pageContainerRef,
        userProfile: userProfile || null,
      }}
    >
      <div className="flex flex-col h-full overflow-y-auto">
        <div
          ref={pageContainerRef}
          className="grow relative flex flex-col overflow-y-auto overflow-x-hidden bg-background"
        >
          {children}
        </div>
      </div>
    </AppContext.Provider>
  );
};

export const useAppContext = () => useContext(AppContext);

export default AppContext;
