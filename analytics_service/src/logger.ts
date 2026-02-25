/**
 * Structured logger with request-scoped context.
 *
 * Uses pino for structured JSON output and Node's AsyncLocalStorage
 * internally so any code in the request call-chain can simply do:
 *
 *   import { logger } from '../logger.js';
 *   logger.info({ sql, rows }, 'query executed');
 *
 * Context fields (teamId, userId, path, …) are attached automatically
 * by the request-context middleware — callers never need to pass them.
 *
 * For nested / scoped context (e.g. pipeline phases), use withContext:
 *
 *   withContext({ phase: 'compile', target: 'clickhouse' }, () => {
 *     logger.info('compiling');  // includes phase + target + request context
 *   });
 *   // phase & target are gone here
 */

import pino from 'pino';
import type { TransportTargetOptions } from 'pino';
import { AsyncLocalStorage } from 'node:async_hooks';
import { SIGNOZ_ENDPOINT, SIGNOZ_TOKEN, SERVICE_NAME, DEPLOYMENT_ENV } from './config/signoz.js';
import { ENVIRONMENT, Environment } from './constants/Environment.js';

const isLocal = ENVIRONMENT === Environment.Local;
const logLevel = process.env.LOG_LEVEL ?? 'info';

// Always write to stdout — pino-pretty for local dev, raw JSON for production.
const stdoutTarget: TransportTargetOptions = isLocal
  ? { target: 'pino-pretty', level: logLevel, options: {} }
  : { target: 'pino/file', level: logLevel, options: {} };

const otelTarget: TransportTargetOptions | null =
  SIGNOZ_TOKEN != null
    ? {
        target: 'pino-opentelemetry-transport',
        level: logLevel,
        options: {
          resourceAttributes: {
            'service.name': SERVICE_NAME,
            'deployment.environment': DEPLOYMENT_ENV,
          },
          logRecordProcessorOptions: [
            {
              exporterOptions: {
                protocol: 'http',
                httpExporterOptions: {
                  url: `${SIGNOZ_ENDPOINT}/v1/logs`,
                  headers: { 'signoz-access-token': SIGNOZ_TOKEN },
                },
              },
            },
          ],
        },
      }
    : null;

const targets: TransportTargetOptions[] = [
  stdoutTarget,
  ...(otelTarget != null ? [otelTarget] : []),
];

const root = pino({
  level: logLevel,
  transport: { targets },
});

const requestStore = new AsyncLocalStorage<pino.Logger>();

const getCurrent = (): pino.Logger => requestStore.getStore() ?? root;

/**
 * Request-scoped logger.
 *
 * Delegates to the context-bound pino instance set by middleware,
 * or falls back to the root logger outside of a request.
 */
export const logger: pino.Logger = new Proxy(root, {
  get(_target, prop) {
    const current = getCurrent();
    const value = Reflect.get(current, prop);
    return typeof value === 'function' ? value.bind(current) : value;
  },
});

/**
 * Run `fn` with additional context fields on the logger.
 *
 * Context is scoped — the extra fields disappear when `fn` returns.
 * Nesting is supported: inner contexts inherit outer contexts.
 */
export const withContext = <T>(bindings: pino.Bindings, fn: () => T): T => {
  const parent = getCurrent();
  return requestStore.run(parent.child(bindings), fn);
};
