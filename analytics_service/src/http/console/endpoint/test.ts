import type { Express } from 'express';

export const test = (app: Express) => {
  app.get('/api/ping', async (req, res) => {
    res.json({ status: 'ok', timestamp: new Date().toISOString() });
  });
};
