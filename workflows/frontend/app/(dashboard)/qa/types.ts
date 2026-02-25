import { TicketMedium, ChatTicket, VoiceTicket, EmailTicket } from '../tickets/types';
import { TimeRange } from '../dashboard/types';

export enum QAPriority {
  P0_BLOCKER = 'P0 - Blocker',
  P1_IMPORTANT = 'P1 - Important',
  P2_GOOD_TO_HAVE = 'P2 - Good to have',
  P3_TO_DISCUSS = 'P3 - To Discuss',
  PENDING = 'Pending Review',
  PASSED = 'Passed',
}

export enum QAStatus {
  ACKNOWLEDGED = 'Acknowledged',
  IN_PROGRESS = 'In progress',
  RESOLVED = 'Resolved',
  ISSUE_INVALID = 'Issue Invalid',
  BACKLOG = 'Backlog',
  CUSTOMER_TEAM = 'Customer Team',
  DUPLICATE = 'Duplicate',
  RE_OPENED = 'Re-Opened',
}

export enum QASortField {
  CREATED_AT = 'created_at',
  REVIEWER_NAME = 'reviewer_name',
  PRIORITY = 'priority',
  STATUS = 'status',
}

export enum QASortOrder {
  ASC = 'asc',
  DESC = 'desc',
}

export interface QATicket {
  id: string;
  agent_template_id: string;
  agent_id: string;
  ticket_id: string;
  ticket_medium: TicketMedium;
  org_id: string;
  flagged_by_id?: string;
  reviewer_id?: string;
  reviewer_name?: string;
  assigned_at?: string;
  created_at: string;
  updated_at: string;
  call_notes: string;
  priority: QAPriority;
  status: QAStatus;
  review_comments: string;
  is_giga_only?: boolean;
  ticket_data?: ChatTicket | VoiceTicket | EmailTicket; // The actual ticket data from Elasticsearch
}

export interface CreateQATicketInput {
  ticket_id: string;
  agent_id: string;
  ticket_medium: string;
  reviewer_name?: string;
  call_notes?: string;
  priority?: string;
  status?: string;
  review_comments?: string;
  is_giga_only?: boolean;
}

export interface QAAttributes {
  reviewers: Array<{
    user_id: string;
    user_name: string;
  }>;
  agents: Array<{
    agent_template_id: string;
    agent_name: string;
  }>;
  statuses: QAStatus[];
  priorities: QAPriority[];
}

export interface QATicketFilters {
  page?: number;
  items_per_page?: number;
  agent_template_id?: string | string[];
  ticket_medium?: TicketMedium;
  reviewer_id?: string | string[];
  priority?: QAPriority | QAPriority[];
  status?: QAStatus | QAStatus[];
  sort_by?: string;
  sort_order?: QASortOrder;
  keyword?: string;
  time_range?: TimeRange;
  is_giga_only?: boolean;
  team_id?: string;
}

export interface QATicketResponse {
  qa_tickets: QATicket[];
  pagination: {
    total: number;
    page: number;
    items_per_page: number;
    total_pages: number;
    has_next: boolean;
    has_previous: boolean;
  };
}

// ------------------- Bulk Auto Assign -------------------

export interface AutoAssignPayload {
  num_tickets: number;
  reviewer_ids: string[];
  from_date: string; // ISO date yyyy-MM-dd
  to_date?: string;
  timezone?: string; // IANA tz string
  ticket_medium?: TicketMedium;
  agent_template_ids?: string[];
}

export interface AutoAssignResponse {
  created_count: number;
  qa_ticket_ids: string[];
}
