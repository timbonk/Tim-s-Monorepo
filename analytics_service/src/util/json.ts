import { logger } from 'src/logger.js';

export const parseJsonResponse = (text: string, label: string): unknown => {
  try {
    return JSON.parse(text);
  } catch {
    logger.error({ responseBody: text }, `${label} returned invalid JSON`);
    throw new Error(`${label} returned invalid JSON: ${text}`);
  }
};
