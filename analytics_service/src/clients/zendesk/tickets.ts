import { z } from 'zod';
import { zendeskFetch } from './fetch.js';

// -- Schemas --

const TicketSchema = z
  .object({
    id: z.number(),
    subject: z.string().nullable(),
    description: z.string().nullable(),
    status: z.string(),
    priority: z.string().nullable(),
    requester_id: z.number(),
    assignee_id: z.number().nullable(),
    organization_id: z.number().nullable(),
    tags: z.array(z.string()),
    created_at: z.string(),
    updated_at: z.string(),
  })
  .passthrough();

const ListTicketsResponseSchema = z.object({
  tickets: z.array(TicketSchema),
  next_page: z.string().nullable(),
  count: z.number(),
});

const CommentSchema = z
  .object({
    id: z.number(),
    type: z.string(),
    author_id: z.number(),
    body: z.string().nullable(),
    html_body: z.string().nullable(),
    plain_body: z.string().nullable(),
    public: z.boolean(),
    created_at: z.string(),
  })
  .passthrough();

const ListCommentsResponseSchema = z.object({
  comments: z.array(CommentSchema),
});

// -- Types --

export type TicketIface = z.infer<typeof TicketSchema>;
export type CommentIface = z.infer<typeof CommentSchema>;

export interface ListTicketsArgsIface {
  page?: number;
  perPage?: number;
}

export interface ListTicketsResponseIface {
  tickets: TicketIface[];
  nextPage: string | null;
  count: number;
}

// -- Functions --

export const listTickets = async (
  subdomain: string,
  accessToken: string,
  args?: ListTicketsArgsIface,
): Promise<ListTicketsResponseIface> => {
  const params: Record<string, string> = {
    sort_by: 'created_at',
    sort_order: 'desc',
  };

  if (args?.page != null) {
    params.page = String(args.page);
  }
  if (args?.perPage != null) {
    params.per_page = String(args.perPage);
  }

  const json = await zendeskFetch({
    subdomain,
    accessToken,
    path: '/api/v2/tickets.json',
    params,
    label: 'Zendesk list tickets',
  });

  const data = ListTicketsResponseSchema.parse(json);
  return {
    tickets: data.tickets,
    nextPage: data.next_page,
    count: data.count,
  };
};

export const getTicketComments = async (
  subdomain: string,
  accessToken: string,
  ticketId: number,
): Promise<CommentIface[]> => {
  const json = await zendeskFetch({
    subdomain,
    accessToken,
    path: `/api/v2/tickets/${ticketId}/comments.json`,
    label: 'Zendesk get ticket comments',
  });

  const data = ListCommentsResponseSchema.parse(json);
  return data.comments;
};
