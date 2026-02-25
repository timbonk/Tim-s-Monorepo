import { TRPCError } from '@trpc/server';
import { z } from 'zod';
import {
  router,
  procedure,
  adminProcedure,
  ownerProcedure,
  internalOwnerProcedure,
} from './init.js';
import * as AccountManagementPipeline from 'src/pipelines/account-management/index.js';

export const accountsRouter = router({
  // Read-only

  listTeamsInCurrentOrg: procedure.query(async ({ ctx }) => {
    const teams = await AccountManagementPipeline.listTeamsInOrg({ user: ctx.user });
    return { teams };
  }),

  listMyTeams: procedure.query(async ({ ctx }) => {
    const teams = await AccountManagementPipeline.listTeamsForUser({ user: ctx.user });
    return { teams };
  }),

  listMembers: procedure
    .input(
      z.object({
        teamId: z.string().uuid(),
      }),
    )
    .query(async ({ ctx, input }) => {
      try {
        const memberships = await AccountManagementPipeline.listMembers({
          teamId: input.teamId,
          user: ctx.user,
        });
        return { memberships };
      } catch (err) {
        if (err instanceof Error) {
          if (err.message === 'Team not found') {
            throw new TRPCError({ code: 'NOT_FOUND', message: err.message });
          }
          if (err.message === 'Access denied') {
            throw new TRPCError({ code: 'FORBIDDEN', message: err.message });
          }
        }
        throw err;
      }
    }),

  // TODO: Check with frontend whether listMemberships is needed or if listMyTeams covers the use case.
  // listMemberships: procedure.query(async ({ ctx }) => {
  //   const memberships = await AccountManagementPipeline.listMemberships({ user: ctx.user });
  //   return { memberships };
  // }),

  // Write

  createTeam: adminProcedure
    .input(
      z.object({
        name: z.string().trim().min(2).max(100),
        description: z.string().trim().max(500).optional().default(''),
      }),
    )
    .mutation(async ({ ctx, input }) => {
      try {
        const team = await AccountManagementPipeline.createTeam({
          name: input.name,
          description: input.description,
          user: ctx.user,
        });
        return { team };
      } catch (err) {
        if (err instanceof Error) {
          if (err.message === 'A team with this name already exists in the organization') {
            throw new TRPCError({ code: 'CONFLICT', message: err.message });
          }
        }
        throw err;
      }
    }),

  updateTeam: internalOwnerProcedure
    .input(
      z.object({
        gitSyncEnabled: z.boolean(),
      }),
    )
    .mutation(async ({ ctx, input }) => {
      try {
        return await AccountManagementPipeline.updateTeam({
          gitSyncEnabled: input.gitSyncEnabled,
          user: ctx.user,
        });
      } catch (err) {
        if (err instanceof Error && err.message === 'Team not found') {
          throw new TRPCError({ code: 'NOT_FOUND', message: err.message });
        }
        throw err;
      }
    }),

  deleteTeam: ownerProcedure
    .input(
      z.object({
        teamId: z.string().uuid(),
      }),
    )
    .mutation(async ({ ctx, input }) => {
      try {
        await AccountManagementPipeline.deleteTeam({
          teamId: input.teamId,
          user: ctx.user,
        });
        return { success: true };
      } catch (err) {
        if (err instanceof Error) {
          if (err.message === 'Team not found') {
            throw new TRPCError({ code: 'NOT_FOUND', message: err.message });
          }
          if (err.message.includes('Cannot delete default team')) {
            throw new TRPCError({ code: 'FORBIDDEN', message: err.message });
          }
        }
        throw err;
      }
    }),

  addMember: adminProcedure
    .input(
      z.object({
        teamId: z.string().uuid(),
        userId: z.string().min(1),
      }),
    )
    .mutation(async ({ ctx, input }) => {
      try {
        const membership = await AccountManagementPipeline.addMember({
          teamId: input.teamId,
          userId: input.userId,
          user: ctx.user,
        });
        return { membership };
      } catch (err) {
        if (err instanceof Error) {
          if (err.message === 'Team not found') {
            throw new TRPCError({ code: 'NOT_FOUND', message: err.message });
          }
          if (err.message === 'User is not a member of this organization') {
            throw new TRPCError({ code: 'BAD_REQUEST', message: err.message });
          }
          if (err.message === 'User is already a member of this team') {
            throw new TRPCError({ code: 'CONFLICT', message: err.message });
          }
        }
        throw err;
      }
    }),

  removeMember: adminProcedure
    .input(
      z.object({
        teamId: z.string().uuid(),
        userId: z.string().min(1),
      }),
    )
    .mutation(async ({ ctx, input }) => {
      try {
        await AccountManagementPipeline.removeMember({
          teamId: input.teamId,
          userId: input.userId,
          user: ctx.user,
        });
        return { success: true };
      } catch (err) {
        if (err instanceof Error) {
          if (err.message === 'Team not found') {
            throw new TRPCError({ code: 'NOT_FOUND', message: err.message });
          }
          if (err.message.includes('Cannot remove the last member')) {
            throw new TRPCError({ code: 'BAD_REQUEST', message: err.message });
          }
        }
        throw err;
      }
    }),
});
