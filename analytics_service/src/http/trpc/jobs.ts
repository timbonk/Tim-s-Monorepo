import { z } from 'zod';
import { router, procedure } from './init.js';
import * as JobsClient from 'src/clients/jobs/index.js';

export const jobsRouter = router({
  // TODO: Add authorization — currently any authenticated user can query any
  // job by ID regardless of team/org ownership.
  getStatus: procedure
    .input(
      z.object({
        jobId: z.string().min(1),
      }),
    )
    .query(async ({ input }) => {
      return JobsClient.getJobStatus(input.jobId);
    }),
});
