/**
 * OpenTelemetry SDK bootstrap — traces only.
 *
 * Loaded via start.ts (dynamic import) before the main entry point so
 * auto-instrumentations can patch Express, pg, pino, HTTP, etc. before
 * they are imported by application code.
 *
 * IMPORTANT: This file must NOT import any application modules (vault,
 * logger, etc.) — doing so would load them into the ESM module cache
 * before sdk.start() registers the instrumentation hooks, and ESM
 * caching means those un-patched versions persist for the entire process.
 *
 * Log export is handled by pino-opentelemetry-transport (see logger.ts),
 * which runs in its own worker thread with independent OTLP config.
 */

import { NodeSDK } from '@opentelemetry/sdk-node';
import { resourceFromAttributes } from '@opentelemetry/resources';
import { getNodeAutoInstrumentations } from '@opentelemetry/auto-instrumentations-node';
import { OTLPTraceExporter } from '@opentelemetry/exporter-trace-otlp-http';
import { SIGNOZ_ENDPOINT, SIGNOZ_TOKEN, SERVICE_NAME, DEPLOYMENT_ENV } from './config/signoz.js';

const signozHeaders = SIGNOZ_TOKEN != null ? { 'signoz-access-token': SIGNOZ_TOKEN } : undefined;

const sdk = new NodeSDK({
  resource: resourceFromAttributes({
    'service.name': SERVICE_NAME,
    'deployment.environment': DEPLOYMENT_ENV,
  }),
  ...(signozHeaders != null
    ? {
        traceExporter: new OTLPTraceExporter({
          url: `${SIGNOZ_ENDPOINT}/v1/traces`,
          headers: signozHeaders,
        }),
      }
    : {}),
  instrumentations: [getNodeAutoInstrumentations()],
});

sdk.start();

// Flush pending spans/logs on shutdown — don't call process.exit() here
// because throng owns the process lifecycle and needs to drain workers first.
process.on('SIGTERM', () => sdk.shutdown().catch(() => {}));
process.on('SIGINT', () => sdk.shutdown().catch(() => {}));
