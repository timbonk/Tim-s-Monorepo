import * as PostgresClient from 'src/clients/postgres/index.js';
import type { Express } from 'express';
import { createClient } from '@clickhouse/client';
import { logger } from 'src/logger.js';

export const connectivity = (app: Express) => {
  app.get('/api/test/postgres/primary', async (req, res) => {
    try {
      const result = await PostgresClient.Primary.query('SELECT 1 as ok');
      res.json({ status: 'ok', result: result.rows[0] });
    } catch (err) {
      logger.error({ err }, 'Primary Postgres connection error');
      res.status(500).json({ status: 'error', message: String(err) });
    }
  });

  app.get('/api/test/postgres/analytics', async (req, res) => {
    try {
      const result = await PostgresClient.Analytics.query('SELECT 1 as ok');
      res.json({ status: 'ok', result: result.rows[0] });
    } catch (err) {
      logger.error({ err }, 'Analytics Postgres connection error');
      res.status(500).json({ status: 'error', message: String(err) });
    }
  });

  app.get('/api/test/clickhouse', async (req, res) => {
    const client = createClient({
      url: `https://${process.env.CLICKHOUSE_HOST ?? ''}:${process.env.CLICKHOUSE_PORT ?? ''}`,
      username: process.env.CLICKHOUSE_USER ?? '',
      password: process.env.CLICKHOUSE_PASSWORD ?? '',
    });

    try {
      const result = await client.query({ query: 'SELECT 1 as ok' });
      const data = await result.json();
      res.json({ status: 'ok', result: data });
    } catch (err) {
      logger.error({ err }, 'ClickHouse connection error');
      res.status(500).json({ status: 'error', message: String(err) });
    } finally {
      await client.close().catch(() => {});
    }
  });
};
