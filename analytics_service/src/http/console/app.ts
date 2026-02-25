import cors from 'cors';
import express from 'express';
import { createExpressMiddleware } from '@trpc/server/adapters/express';
import { attach } from './endpoint/index.js';
import { AUTH_EXEMPT_PATHS, CORS_ORIGINS } from './constants.js';
import { ENVIRONMENT } from 'src/constants/Environment.js';
import { requireAuth, requireServiceAuth } from '../middleware/auth.js';
import { requestContext } from '../middleware/request-context.js';
import { appRouter } from '../trpc/router.js';
import { createContext } from '../trpc/context.js';

export const createApp = () => {
  const app = express();

  app.use(
    cors({
      origin: CORS_ORIGINS[ENVIRONMENT] ?? false,
      credentials: true,
    }),
  );

  app.use((req, res, next) => {
    if (AUTH_EXEMPT_PATHS.has(req.path)) {
      return next();
    }
    // /internal/* routes use service-to-service token auth (no req.user needed)
    if (req.path.startsWith('/internal/')) {
      return requireServiceAuth(req, res, next);
    }
    return requireAuth(req, res, next);
  });

  // Seed request-scoped logger context (must be after auth so req.user is set)
  app.use(requestContext);

  app.get('/health', (req, res) => {
    res.json({ status: 'ok', timestamp: new Date().toISOString() });
  });

  app.use('/trpc', createExpressMiddleware({ router: appRouter, createContext }));

  app.use('/internal', express.json({ limit: '5mb', strict: true }));
  attach(app);

  return app;
};
