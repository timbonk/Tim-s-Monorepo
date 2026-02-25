import { createRequire } from 'module';
const require = createRequire(import.meta.url);
const exitHook = require('async-exit-hook');

import { ENVIRONMENT, Environment } from 'src/constants/Environment.js';
import { logger } from 'src/logger.js';

import pg from 'pg';

interface MkPoolArgsIface {
  databaseUrl: string;
  connectionTimeoutMs: number;
  idleTimeoutMs: number;
  maxConnections: number;
}

export interface PoolInstanceIface {
  pool: pg.Pool;
  cleanup: PoolCleanupCallback;
  active: boolean;
}

type PoolCleanupCallback = () => Promise<void>;

export const mkPool = (args: MkPoolArgsIface): PoolInstanceIface => {
  const sslOpts =
    ENVIRONMENT === Environment.Local
      ? {}
      : {
          ssl: {
            rejectUnauthorized: false,
          },
        };

  const pool = new pg.Pool({
    connectionString: args.databaseUrl,
    connectionTimeoutMillis: args.connectionTimeoutMs,
    idleTimeoutMillis: args.idleTimeoutMs,
    max: args.maxConnections,
    ...sslOpts,
  });

  pool.on('error', (err) => {
    logger.error({ err }, 'idle pool client error');
  });

  const instance: PoolInstanceIface = {
    pool,
    cleanup: async (): Promise<void> => {
      await pool.end();
      instance.active = false;
      logger.info('shut down pool');
    },
    active: true,
  };

  exitHook((done: () => void) => {
    instance.cleanup().then(done, done);
  });

  return instance;
};
