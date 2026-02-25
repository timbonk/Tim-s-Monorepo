import type { Express } from 'express';
import { test } from './test.js';

export const attach = (app: Express) => {
  test(app);
};
