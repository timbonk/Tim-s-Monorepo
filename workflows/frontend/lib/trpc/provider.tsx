'use client';

import { useQueryClient } from '@tanstack/react-query';
import { trpc, trpcClient } from './client';

export const TRPCProvider = ({ children }: { children: React.ReactNode }) => {
  const queryClient = useQueryClient();

  return (
    <trpc.Provider client={trpcClient} queryClient={queryClient}>
      {children}
    </trpc.Provider>
  );
};
