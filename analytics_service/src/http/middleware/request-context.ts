/**
 * Express middleware that seeds the request-scoped logger context.
 *
 * Must run AFTER auth middleware (so req.user is available) and BEFORE
 * route handlers. Every logger.info / logger.error call within the
 * request automatically includes these fields.
 */

import type { RequestHandler } from 'express';
import { withContext } from 'src/logger.js';

export const requestContext: RequestHandler = (req, _res, next) => {
  const bindings: Record<string, unknown> = {
    method: req.method,
    path: req.path,
  };

  if (req.user != null) {
    bindings.userId = req.user.userId;
    bindings.teamId = req.user.teamId;
  }

  withContext(bindings, () => next());
};
