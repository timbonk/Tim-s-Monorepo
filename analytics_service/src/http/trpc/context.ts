import type { CreateExpressContextOptions } from '@trpc/server/adapters/express';
import type { AuthUserIface } from '../middleware/auth.js';

export interface ContextIface {
  user: AuthUserIface;
}

export const createContext = ({ req }: CreateExpressContextOptions): ContextIface => {
  if (req.user == null) {
    throw new Error('requireAuth middleware must run before createContext');
  }

  return { user: req.user };
};
