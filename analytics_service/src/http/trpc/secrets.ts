import { TRPCError } from '@trpc/server';
import { z } from 'zod';
import { router, procedure, adminProcedure } from './init.js';
import * as TeamSecretsPipeline from 'src/pipelines/team-secrets/index.js';

const SECRET_NAME_REGEX = /^[A-Za-z][A-Za-z0-9_-]{0,99}$/;

export const secretsRouter = router({
  // Read-only

  list: procedure
    .input(
      z.object({
        includeDisabled: z.boolean().optional().default(false),
      }),
    )
    .query(async ({ ctx, input }) => {
      const secrets = await TeamSecretsPipeline.listSecrets({
        includeDisabled: input.includeDisabled,
        user: ctx.user,
      });
      return { secrets };
    }),

  get: procedure
    .input(
      z.object({
        secretId: z.string().min(1),
      }),
    )
    .query(async ({ ctx, input }) => {
      try {
        const secret = await TeamSecretsPipeline.getSecret({
          secretId: input.secretId,
          user: ctx.user,
        });
        return { secret };
      } catch (err) {
        if (err instanceof Error && err.message === 'Secret not found') {
          throw new TRPCError({ code: 'NOT_FOUND', message: err.message });
        }
        throw err;
      }
    }),

  auditLogs: procedure
    .input(
      z.object({
        secretId: z.string().min(1),
        limit: z.number().int().min(1).max(100).optional().default(50),
      }),
    )
    .query(async ({ ctx, input }) => {
      try {
        const auditLogs = await TeamSecretsPipeline.getAuditLogs({
          secretId: input.secretId,
          limit: input.limit,
          user: ctx.user,
        });
        return { auditLogs };
      } catch (err) {
        if (err instanceof Error && err.message === 'Secret not found') {
          throw new TRPCError({ code: 'NOT_FOUND', message: err.message });
        }
        throw err;
      }
    }),

  // Write

  create: adminProcedure
    .input(
      z.object({
        name: z.string().regex(SECRET_NAME_REGEX, {
          message:
            'Name must start with a letter and contain only alphanumeric characters, underscores, and hyphens',
        }),
        description: z.string().max(2048).optional().default(''),
        secretValue: z.string().min(1).max(65536),
      }),
    )
    .mutation(async ({ ctx, input }) => {
      try {
        const secret = await TeamSecretsPipeline.createSecret({
          name: input.name,
          description: input.description,
          secretValue: input.secretValue,
          user: ctx.user,
        });
        return { secret };
      } catch (err) {
        if (err instanceof Error) {
          if (
            err.message === 'A secret with this name already exists' ||
            err.message.includes('scheduled for deletion')
          ) {
            throw new TRPCError({ code: 'BAD_REQUEST', message: err.message });
          }
        }
        throw err;
      }
    }),

  rotate: adminProcedure
    .input(
      z.object({
        secretId: z.string().min(1),
        secretValue: z.string().min(1).max(65536),
      }),
    )
    .mutation(async ({ ctx, input }) => {
      try {
        const secret = await TeamSecretsPipeline.rotateSecret({
          secretId: input.secretId,
          secretValue: input.secretValue,
          user: ctx.user,
        });
        return { secret };
      } catch (err) {
        if (err instanceof Error) {
          if (err.message === 'Secret not found') {
            throw new TRPCError({ code: 'NOT_FOUND', message: err.message });
          }
          if (err.message === 'Cannot rotate a disabled secret') {
            throw new TRPCError({ code: 'BAD_REQUEST', message: err.message });
          }
        }
        throw err;
      }
    }),

  disable: adminProcedure
    .input(
      z.object({
        secretId: z.string().min(1),
      }),
    )
    .mutation(async ({ ctx, input }) => {
      try {
        const secret = await TeamSecretsPipeline.disableSecret({
          secretId: input.secretId,
          user: ctx.user,
        });
        return { secret };
      } catch (err) {
        if (err instanceof Error) {
          if (err.message === 'Secret not found') {
            throw new TRPCError({ code: 'NOT_FOUND', message: err.message });
          }
          if (err.message === 'Secret is already disabled') {
            throw new TRPCError({ code: 'BAD_REQUEST', message: err.message });
          }
        }
        throw err;
      }
    }),

  enable: adminProcedure
    .input(
      z.object({
        secretId: z.string().min(1),
      }),
    )
    .mutation(async ({ ctx, input }) => {
      try {
        const secret = await TeamSecretsPipeline.enableSecret({
          secretId: input.secretId,
          user: ctx.user,
        });
        return { secret };
      } catch (err) {
        if (err instanceof Error) {
          if (err.message === 'Secret not found') {
            throw new TRPCError({ code: 'NOT_FOUND', message: err.message });
          }
          if (err.message === 'Secret is already active') {
            throw new TRPCError({ code: 'BAD_REQUEST', message: err.message });
          }
        }
        throw err;
      }
    }),
});
