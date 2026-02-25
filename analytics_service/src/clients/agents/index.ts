import { z } from 'zod';
import { logger } from 'src/logger.js';
import * as Util from 'src/util/index.js';
import { agentsRequest } from './utils.js';
import type { MappingType } from './types.js';

const MappingResponseSchema = z.record(z.string(), z.unknown());

export const fetchMapping = async (mappingType: MappingType): Promise<Record<string, unknown>> => {
  const { ok, status, rawData } = await agentsRequest({
    path: `/mapping/get_mapping?mapping_type=${encodeURIComponent(mappingType)}`,
  });

  if (!ok) {
    const msg = `Failed to fetch ${mappingType} mapping from agents service: ${status}`;
    logger.error(msg);
    throw new Error(msg);
  }

  const json = Util.Json.parseJsonResponse(rawData, `fetchMapping(${mappingType})`);
  return MappingResponseSchema.parse(json);
};
