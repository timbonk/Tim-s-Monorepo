import { router, procedure } from './init.js';
import { accountsRouter } from './accounts.js';
import { jobsRouter } from './jobs.js';
import { ticketsRouter } from './tickets.js';
import { secretsRouter } from './secrets.js';

export const appRouter = router({
  ping: procedure.query(() => {
    return {
      status: 'ok',
      timestamp: new Date().toISOString(),
    };
  }),
  accounts: accountsRouter,
  jobs: jobsRouter,
  tickets: ticketsRouter,
  secrets: secretsRouter,
});

export type AppRouterType = typeof appRouter;
