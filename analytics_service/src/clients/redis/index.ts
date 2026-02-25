import { createRequire } from 'module';
const require = createRequire(import.meta.url);
const exitHook = require('async-exit-hook');

import { createClient } from 'redis';
import type { RedisClientType } from 'redis';

import { logger } from 'src/logger.js';

const url = process.env['REDIS_PRIMARY_URL'];

if (url == null) {
  throw new Error('REDIS_PRIMARY_URL environment variable is not set');
}

export const client: RedisClientType = createClient({ url });

client.on('error', (err) => {
  logger.error({ err }, 'redis client error');
});

client.on('ready', () => {
  logger.info('redis client connected');
});

await client.connect();

exitHook((done: () => void) => {
  client
    .quit()
    .then(() => {
      logger.info('redis client shut down');
      done();
    })
    .catch(done);
});

export * as Keys from './keys.js';
