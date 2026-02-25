import type pg from 'pg';

import type { PoolInstanceIface } from './mkPool.js';

import type { ScopedClientIface, TypedQuery } from 'src/clients/postgres/iface/index.js';

import { logger } from 'src/logger.js';

const DEFAULT_QUERY_TIMEOUT_MS = 30000;

export interface ConfigIface {
  queryTimeoutMs?: number;
}

const mkTimeoutRace = (
  ms: number,
  onTimeout: () => void,
): { promise: Promise<never>; clear: () => void } => {
  let timeoutId: ReturnType<typeof setTimeout>;
  const promise = new Promise<never>((_, reject) => {
    timeoutId = setTimeout(() => {
      onTimeout();
      reject(new Error('Query timeout'));
    }, ms);
  });
  // Prevent unhandled rejection if timer fires before Promise.race attaches a handler
  // (e.g. during clientSetup). Promise.race still receives the rejection.
  promise.catch(() => {});
  const clear = () => clearTimeout(timeoutId);
  return { promise, clear };
};

export const mkPoolQuery =
  (
    ns: string,
    poolInstance: PoolInstanceIface,
    clientSetup?: (client: pg.PoolClient) => Promise<void>,
  ) =>
  async <E extends pg.QueryResultRow>(
    q: string | TypedQuery<E>,
    params: any[] = [],
    config?: ConfigIface,
  ): Promise<pg.QueryResult<E>> => {
    const queryText = typeof q === 'string' ? q : q.query;
    const poolClient = await poolInstance.pool.connect();
    let released = false;

    const releaseClient = (destroy: boolean = false) => {
      if (!released && poolInstance.active) {
        released = true;
        poolClient.release(destroy);
      }
    };

    const timeout = mkTimeoutRace(config?.queryTimeoutMs ?? DEFAULT_QUERY_TIMEOUT_MS, () => {
      /**
       * Note: no way in `node-postgres` to cancel queries. We might be able to build something in userland.
       * See https://github.com/brianc/node-postgres/issues/773
       *
       * release(true) destroys the connection instead of returning it to the pool,
       * since a query is still in-flight on this client.
       */
      releaseClient(true);
      logger.warn({ ns, queryText: queryText.replace(/\n+/g, ' '), params }, 'query timeout');
    });

    try {
      if (clientSetup != null) {
        await clientSetup(poolClient);
      }

      const res = await Promise.race([poolClient.query<E>(queryText, params), timeout.promise]);
      timeout.clear();
      releaseClient();
      return res;
    } catch (err: any) {
      timeout.clear();
      releaseClient();
      logger.error({ ns, queryText: queryText.replace(/\n+/g, ' '), params, err }, 'query error');
      throw err;
    }
  };

export const mkUseTransaction =
  (
    ns: string,
    poolInstance: PoolInstanceIface,
    clientSetup?: (client: pg.PoolClient) => Promise<void>,
  ) =>
  async (
    cb: (scopedCli: ScopedClientIface) => Promise<void>,
    config?: ConfigIface,
  ): Promise<void> => {
    const poolClient = await poolInstance.pool.connect();
    let released = false;

    const releaseClient = (destroy: boolean = false) => {
      if (!released && poolInstance.active) {
        released = true;
        poolClient.release(destroy);
      }
    };

    const queryOps: {
      text: string;
      params: any[];
    }[] = [];

    const transactionQuery = async <E extends pg.QueryResultRow>(
      text: string,
      params: any[] = [],
    ): Promise<pg.QueryResult<E>> => {
      queryOps.push({ text, params });

      if (!released && poolInstance.active) {
        return poolClient.query<E>(text, params);
      }
      throw Error('Pool not available');
    };

    const timeout = mkTimeoutRace(config?.queryTimeoutMs ?? DEFAULT_QUERY_TIMEOUT_MS, () => {
      /**
       * Note: no way in `node-postgres` to cancel queries. We might be able to build something in userland.
       * See https://github.com/brianc/node-postgres/issues/773
       *
       * release(true) destroys the connection instead of returning it to the pool,
       * since a transaction is still open on this client.
       */
      releaseClient(true);
      logger.warn({ ns, queryOps }, 'transaction timeout');
    });

    try {
      if (clientSetup != null) {
        await clientSetup(poolClient);
      }

      await Promise.race([
        (async () => {
          await poolClient.query('BEGIN');
          await cb({ query: transactionQuery });
          await poolClient.query('COMMIT');
        })(),
        timeout.promise,
      ]);

      timeout.clear();
      releaseClient();
    } catch (err: any) {
      timeout.clear();

      if (!released && poolInstance.active) {
        let rollbackFailed = false;
        try {
          await poolClient.query('ROLLBACK');
        } catch (_) {
          rollbackFailed = true;
        }
        releaseClient(rollbackFailed);
      }

      logger.error({ ns, queryOps, err }, 'transaction error');
      throw err;
    }
  };
