import { TRPCError } from '@trpc/server';
import { z } from 'zod';
import { router, procedure } from './init.js';
import * as TicketLookupPipeline from 'src/pipelines/ticket-lookup/index.js';
import { FIELD_METADATA } from 'src/dal/psql/Analytics.js';

// Derive valid sort columns from FIELD_METADATA (same source as query-builder validation)
const VALID_SORT_COLUMNS = new Set(Object.values(FIELD_METADATA).map((m) => m.column));

export const ticketsRouter = router({
  getById: procedure
    .input(z.object({ conversationId: z.string().min(1) }))
    .query(async ({ ctx, input }) => {
      const ticket = await TicketLookupPipeline.getTicketSheet(
        ctx.user.teamId,
        input.conversationId,
      );
      if (ticket == null) {
        throw new TRPCError({
          code: 'NOT_FOUND',
          message: `Ticket not found: ${input.conversationId}`,
        });
      }

      return { ticket };
    }),

  list: procedure
    .input(
      z.object({
        query: z.string().optional(),
        page: z.number().int().min(1).default(1),
        itemsPerPage: z.number().int().min(1).max(100).default(50),
        sortBy: z
          .string()
          .default('c.created_at')
          .refine((v) => VALID_SORT_COLUMNS.has(v), { message: 'Invalid sort column' }),
        sortOrder: z.enum(['ASC', 'DESC']).default('DESC'),
      }),
    )
    .query(async ({ ctx, input }) => {
      const result = await TicketLookupPipeline.listTickets(
        ctx.user.teamId,
        input.query ?? null,
        { page: input.page, itemsPerPage: input.itemsPerPage },
        { column: input.sortBy, direction: input.sortOrder },
      );

      return result;
    }),
});
