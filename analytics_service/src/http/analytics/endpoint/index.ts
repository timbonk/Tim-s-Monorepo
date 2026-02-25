import { connectivity } from './connectivity.js';
import { conversations } from './conversations.js';
import type { Express } from 'express';
import { test } from './test.js';

export const attach = (app: Express) => {
  test(app);
  connectivity(app);
  conversations(app);
};
