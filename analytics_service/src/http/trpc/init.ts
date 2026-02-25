import { initTRPC, TRPCError } from '@trpc/server';
import superjson from 'superjson';
import type { ContextIface } from './context.js';
import { AuthRole } from '../middleware/auth.js';

const t = initTRPC.context<ContextIface>().create({ transformer: superjson });

export const router = t.router;
export const procedure = t.procedure;

const ADMIN_ROLES: ReadonlySet<AuthRole> = new Set([
  AuthRole.ADMIN,
  AuthRole.OWNER,
  AuthRole.INTERNAL_OWNER,
]);

export const adminProcedure = procedure.use(async ({ ctx, next }) => {
  if (!ADMIN_ROLES.has(ctx.user.role)) {
    throw new TRPCError({
      code: 'FORBIDDEN',
      message: 'This action requires Admin or Owner role',
    });
  }
  return next();
});

const OWNER_ROLES: ReadonlySet<AuthRole> = new Set([AuthRole.OWNER, AuthRole.INTERNAL_OWNER]);

export const ownerProcedure = procedure.use(async ({ ctx, next }) => {
  if (!OWNER_ROLES.has(ctx.user.role)) {
    throw new TRPCError({
      code: 'FORBIDDEN',
      message: 'This action requires Owner role',
    });
  }
  return next();
});

export const internalOwnerProcedure = procedure.use(async ({ ctx, next }) => {
  if (ctx.user.role !== AuthRole.INTERNAL_OWNER) {
    throw new TRPCError({
      code: 'FORBIDDEN',
      message: 'This action requires Internal Owner role',
    });
  }
  return next();
});
