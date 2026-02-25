import { createTRPCReact } from '@trpc/react-query';
import { httpBatchLink } from '@trpc/client';
import superjson from 'superjson';
import { getDefaultStore } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { currentTeamAtom } from '@/jotai/teams';
import type { AppRouterType } from '@analytics-service/http/trpc/router';

export const trpc = createTRPCReact<AppRouterType>();

const store = getDefaultStore();

const getBaseUrl = () => process.env.NEXT_PUBLIC_ANALYTICS_TRPC_URL ?? 'http://localhost:4000/trpc';

export const trpcClient = trpc.createClient({
  links: [
    httpBatchLink({
      url: getBaseUrl(),
      transformer: superjson,
      headers: () => {
        const headers: Record<string, string> = {};

        const token = store.get(activeOrgTokenAtom);
        if (token != null) {
          headers['Authorization'] = `Bearer ${token}`;
        }

        const team = store.get(currentTeamAtom);
        if (team?.id != null) {
          headers['X-Team-Id'] = team.id;
        }

        return headers;
      },
    }),
  ],
});
