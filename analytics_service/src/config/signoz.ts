/**
 * SigNoz OTLP configuration — shared by instrumentation.ts and logger.ts.
 *
 * This file must remain free of side effects and application module imports
 * so that instrumentation.ts can safely import it before sdk.start().
 */

export const SIGNOZ_ENDPOINT = process.env.SIGNOZ_ENDPOINT ?? 'https://ingest.us.signoz.cloud:443';
export const SIGNOZ_TOKEN = process.env.SIGNOZ_ACCESS_TOKEN ?? null;
export const SERVICE_NAME = 'analytics';
export const DEPLOYMENT_ENV = process.env.ENV ?? 'local';
