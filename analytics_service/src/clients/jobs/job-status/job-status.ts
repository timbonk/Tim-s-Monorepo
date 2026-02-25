import { logger } from 'src/logger.js';
import * as Util from 'src/util/index.js';
import { jobsRequest } from '../utils.js';
import { GetJobStatusResponseSchema } from '../schemas.js';
import type { GetJobStatusResponseIface } from '../schemas.js';

// NOTE: The jobs service returns NOT_FOUND as a 404 with a valid JSON body
// (e.g. {"status": "NOT_FOUND", "message": "..."}), so we intentionally
// ignore the HTTP status and just parse the response body.
export const getJobStatus = async (jobId: string): Promise<GetJobStatusResponseIface> => {
  const { rawData } = await jobsRequest({ path: `/job/${jobId}` });

  const json = Util.Json.parseJsonResponse(rawData, 'get_job_status');
  return GetJobStatusResponseSchema.parse(json);
};

export const cancelJob = async (jobId: string): Promise<boolean> => {
  try {
    const { status } = await jobsRequest({
      path: `/jobs/cancel/${jobId}`,
      method: 'POST',
    });

    return status === 200;
  } catch (err) {
    logger.error(`Exception in cancel_job: ${err}`);
    return false;
  }
};
