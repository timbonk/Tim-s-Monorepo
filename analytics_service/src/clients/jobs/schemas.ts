import { z } from 'zod';

// NOTE: The jobs service returns NOT_FOUND as a 404 with a valid JSON body
// (e.g. {"status": "NOT_FOUND", "message": "..."}), so callers intentionally
// ignore the HTTP status and just parse the response body.
export const GetJobStatusResponseSchema = z.object({
  status: z.enum(['STARTED', 'PROCESSING', 'COMPLETED', 'FAILED', 'NOT_FOUND', 'CANCELLED']),
  message: z.string(),
  summary: z.union([z.record(z.string(), z.any()), z.null()]).optional(),
});

export const JobQueuedResponseSchema = z.object({
  job_id: z.string(),
});

export type GetJobStatusResponseIface = z.infer<typeof GetJobStatusResponseSchema>;
export type JobQueuedResponseIface = z.infer<typeof JobQueuedResponseSchema>;
