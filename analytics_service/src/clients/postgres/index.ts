import pgProtocol from 'pg-protocol';
import { mkPool } from './lib/mkPool.js';
import { mkPoolQuery, mkUseTransaction } from './lib/mkPoolQuery.js';

export const { DatabaseError } = pgProtocol;

const parseIntEnv = (value: string | undefined, fallback: number): number =>
  value != null && !isNaN(parseInt(value)) ? parseInt(value) : fallback;

// ---------------------------------------------------------------------------
// Primary pool
// ---------------------------------------------------------------------------

const DATABASE_PRIMARY_URL = process.env.DATABASE_PRIMARY_URL;

if (DATABASE_PRIMARY_URL == null) {
  throw new Error(`Expected in env <DATABASE_PRIMARY_URL>`);
}

const primaryPool = mkPool({
  databaseUrl: DATABASE_PRIMARY_URL,
  connectionTimeoutMs: parseIntEnv(process.env.DATABASE_PRIMARY_CONNECTION_TIMEOUT, 10000),
  idleTimeoutMs: parseIntEnv(process.env.DATABASE_PRIMARY_IDLE_TIMEOUT, 1000),
  maxConnections: parseIntEnv(process.env.DATABASE_PRIMARY_MAX_CONNECTIONS, 6),
});

export const Primary = {
  query: mkPoolQuery('PostgresClient.Primary.query', primaryPool),
  useTransaction: mkUseTransaction('PostgresClient.Primary.useTransaction', primaryPool),
};

// ---------------------------------------------------------------------------
// Analytics pool
// ---------------------------------------------------------------------------

const DATABASE_ANALYTICS_URL = process.env.DATABASE_ANALYTICS_URL;

if (DATABASE_ANALYTICS_URL == null) {
  throw new Error(`Expected in env <DATABASE_ANALYTICS_URL>`);
}

const analyticsPool = mkPool({
  databaseUrl: DATABASE_ANALYTICS_URL,
  connectionTimeoutMs: parseIntEnv(process.env.DATABASE_ANALYTICS_CONNECTION_TIMEOUT, 10000),
  idleTimeoutMs: parseIntEnv(process.env.DATABASE_ANALYTICS_IDLE_TIMEOUT, 1000),
  maxConnections: parseIntEnv(process.env.DATABASE_ANALYTICS_MAX_CONNECTIONS, 6),
});

export const Analytics = {
  query: mkPoolQuery('PostgresClient.Analytics.query', analyticsPool),
  useTransaction: mkUseTransaction('PostgresClient.Analytics.useTransaction', analyticsPool),
};
