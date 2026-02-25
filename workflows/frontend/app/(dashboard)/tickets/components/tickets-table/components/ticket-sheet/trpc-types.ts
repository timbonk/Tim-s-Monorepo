import { ResolutionStatus } from '@/app/(dashboard)/tickets/types';
import type { SessionAnalysis } from '@/app/(dashboard)/tickets/types';
import { CustomFieldType } from '@/app/(dashboard)/custom_fields/types';
import type { OpenAIMessage } from '@/app/(dashboard)/agents/types';
import { MessageRole } from '@/app/(dashboard)/agents/types';
import type { ToolCall } from '@/app/(dashboard)/agents/types';
import type { inferRouterOutputs } from '@trpc/server';
import type { AppRouterType } from '@analytics-service/http/trpc/router';
import {
  Medium,
  Channel,
  ConversationStatus,
  Sentiment,
  HallucinationSeverity,
  HallucinationType,
  Environment,
  MessageRole as BackendMessageRole,
  ResolutionStatus as BackendResolutionStatus,
} from '@analytics-service/dal/psql/Analytics';

// ── Inferred types from tRPC router ──

type RouterOutput = inferRouterOutputs<AppRouterType>;

export type TicketSheet = RouterOutput['tickets']['getById']['ticket'];
export type TicketAnalysis = NonNullable<TicketSheet['analysis']>;
// Raw custom field row from the EAV table (4 nullable value columns, only one populated per row)
type RawCustomField = TicketSheet['custom_fields'][number];

// Collapsed shape: picks the non-null value column and infers the type
export interface ResolvedCustomField {
  field_name: string;
  field_type: 'string' | 'number' | 'boolean' | 'object' | null;
  value: string | number | boolean | Record<string, unknown> | null;
}

const resolveOne = (f: RawCustomField): ResolvedCustomField => {
  if (f.string_val != null)
    return { field_name: f.field_name, value: f.string_val, field_type: 'string' };
  if (f.number_val != null)
    return { field_name: f.field_name, value: f.number_val, field_type: 'number' };
  if (f.boolean_val != null)
    return { field_name: f.field_name, value: f.boolean_val, field_type: 'boolean' };
  if (f.json_val != null)
    return { field_name: f.field_name, value: f.json_val, field_type: 'object' };
  return { field_name: f.field_name, value: null, field_type: null };
};

export const resolveCustomFields = (fields: RawCustomField[]): ResolvedCustomField[] =>
  fields.map(resolveOne);

type ResolvedFieldType = NonNullable<ResolvedCustomField['field_type']>;

// ── Enum-to-label mappings ──

export const MEDIUM_LABELS: Record<Medium, string> = {
  [Medium.Unknown]: 'unknown',
  [Medium.Voice]: 'voice',
  [Medium.Chat]: 'chat',
  [Medium.Email]: 'email',
  [Medium.Translation]: 'translation',
};

export const CHANNEL_LABELS: Record<Channel, string> = {
  [Channel.Unknown]: 'unknown',
  [Channel.Phone]: 'phone',
  [Channel.WebVoice]: 'web_voice',
  [Channel.Sip]: 'sip',
  [Channel.Sms]: 'sms',
  [Channel.WhatsApp]: 'whatsapp',
  [Channel.WebWidget]: 'web_widget',
  [Channel.Slack]: 'slack',
  [Channel.Teams]: 'teams',
  [Channel.Telegram]: 'telegram',
  [Channel.Api]: 'api',
  [Channel.Email]: 'email',
};

export const STATUS_LABELS: Record<ConversationStatus, string> = {
  [ConversationStatus.Unknown]: 'unknown',
  [ConversationStatus.Active]: 'active',
  [ConversationStatus.AwaitingCustomer]: 'awaiting_customer',
  [ConversationStatus.UserEnded]: 'user_ended',
  [ConversationStatus.AgentEnded]: 'agent_ended',
  [ConversationStatus.Transferred]: 'transferred',
  [ConversationStatus.Failed]: 'failed',
  [ConversationStatus.Unreachable]: 'unreachable',
  [ConversationStatus.Voicemail]: 'voicemail',
  [ConversationStatus.Expired]: 'expired',
};

export const SENTIMENT_LABELS: Record<Sentiment, string> = {
  [Sentiment.Unknown]: 'unknown',
  [Sentiment.VeryHappy]: 'very_happy',
  [Sentiment.Happy]: 'happy',
  [Sentiment.Neutral]: 'neutral',
  [Sentiment.Unhappy]: 'unhappy',
};

export const HALLUCINATION_SEVERITY_LABELS: Record<HallucinationSeverity, string> = {
  [HallucinationSeverity.None]: 'None',
  [HallucinationSeverity.Low]: 'Low',
  [HallucinationSeverity.High]: 'High',
};

export const HALLUCINATION_TYPE_LABELS: Record<HallucinationType, string> = {
  [HallucinationType.Unknown]: 'unknown',
  [HallucinationType.ToolMismatch]: 'tool_mismatch',
  [HallucinationType.FalseInformation]: 'false_information',
  [HallucinationType.ResolutionFabrication]: 'resolution_fabrication',
  [HallucinationType.Other]: 'other',
};

export const RESOLUTION_STATUS_LABELS: Record<BackendResolutionStatus, string> = {
  [BackendResolutionStatus.Unknown]: 'unknown',
  [BackendResolutionStatus.Resolved]: 'resolved',
  [BackendResolutionStatus.Abandoned]: 'abandoned',
  [BackendResolutionStatus.NotApplicable]: 'not_applicable',
  [BackendResolutionStatus.Transferred]: 'transferred',
};

// ── Ticket list row mapping (table view) ──

type TicketListRow = RouterOutput['tickets']['list']['tickets'][number];

export const mapTicketListRow = (row: TicketListRow) => {
  const sentiment = row.sentiment != null ? (SENTIMENT_LABELS[row.sentiment] ?? null) : null;
  const resolution_status =
    row.resolution_status != null
      ? (RESOLUTION_STATUS_LABELS[row.resolution_status] ?? null)
      : null;

  return {
    ...row,
    // Date → epoch ms to match REST contract (CommonTicketFields expects number)
    created_at: dateToEpochMs(row.created_at),
    updated_at: dateToEpochMs(row.updated_at),
    finished_at: dateToEpochMs(row.finished_at),
    medium: MEDIUM_LABELS[row.medium] ?? null,
    channel: CHANNEL_LABELS[row.channel] ?? null,
    status: STATUS_LABELS[row.status] ?? null,
    sentiment,
    resolution_status,
    hallucination_severity:
      row.hallucination_severity != null
        ? (HALLUCINATION_SEVERITY_LABELS[row.hallucination_severity] ?? null)
        : null,
    hallucination_type:
      row.hallucination_type != null
        ? (HALLUCINATION_TYPE_LABELS[row.hallucination_type] ?? null)
        : null,
    environment: ENVIRONMENT_LABELS[row.environment] ?? null,
    // Table column keys use dot notation (e.g. "session_analysis.sentiment")
    session_analysis: {
      sentiment,
      resolution_status,
      summary: row.summary ?? null,
      tags: row.tags ?? [],
    },
    // REST returns duration_seconds; DB stores call_duration_ms
    duration_seconds: msToSeconds(row.call_duration_ms ?? null),
  };
};

// ── Constants ──

export const FIELD_TYPE_TO_CUSTOM_FIELD_TYPE: Record<ResolvedFieldType, CustomFieldType> = {
  string: CustomFieldType.STRING,
  number: CustomFieldType.NUMBER,
  boolean: CustomFieldType.BOOLEAN,
  object: CustomFieldType.OBJECT,
};

export const ENVIRONMENT_LABELS: Record<Environment, string> = {
  [Environment.Production]: 'prod',
  [Environment.Development]: 'dev',
  [Environment.Staging]: 'staging',
  [Environment.Test]: 'test',
};

export { Environment };

export const msToSeconds = (ms: number | null): number | null => (ms != null ? ms / 1000 : null);

const dateToEpochMs = (d: string | Date | null): number | null =>
  d != null ? new Date(d).getTime() : null;

export const RESOLUTION_NUM_TO_ENUM: Record<BackendResolutionStatus, ResolutionStatus> = {
  [BackendResolutionStatus.Unknown]: ResolutionStatus.NOT_APPLICABLE,
  [BackendResolutionStatus.Resolved]: ResolutionStatus.RESOLVED,
  [BackendResolutionStatus.Abandoned]: ResolutionStatus.ABANDONED,
  [BackendResolutionStatus.NotApplicable]: ResolutionStatus.NOT_APPLICABLE,
  [BackendResolutionStatus.Transferred]: ResolutionStatus.TRANSFERRED,
};

/** Minimal adapter so ResolutionStatusBadge (which expects SessionAnalysis) can render. */
export const toSessionAnalysisForBadge = (analysis: TicketAnalysis): SessionAnalysis => ({
  sentiment_reasoning: analysis.sentiment_reasoning,
  summary: analysis.summary ?? '',
  sentiment: SENTIMENT_LABELS[analysis.sentiment] ?? 'unknown',
  tags: analysis.tags ?? [],
  resolution_reasoning: analysis.resolution_reasoning,
  resolution_status:
    RESOLUTION_NUM_TO_ENUM[analysis.resolution_status] ?? ResolutionStatus.NOT_APPLICABLE,
  transfer_summary: analysis.transfer_summary ?? '',
});

// ── Message mapping ──

const ROLE_NUM_TO_OPENAI: Record<BackendMessageRole, OpenAIMessage['role']> = {
  [BackendMessageRole.Unknown]: 'unknown',
  [BackendMessageRole.User]: MessageRole.USER,
  [BackendMessageRole.Assistant]: MessageRole.ASSISTANT,
  [BackendMessageRole.System]: MessageRole.SYSTEM,
  [BackendMessageRole.Tool]: MessageRole.TOOL,
  [BackendMessageRole.HumanAgent]: 'unknown', // no OpenAI equivalent
};

const isToolCalls = (v: unknown): v is ToolCall[] => Array.isArray(v);

export const mapMessagesToOpenAI = (messages: TicketSheet['messages']): OpenAIMessage[] =>
  messages.map((m) => ({
    role: ROLE_NUM_TO_OPENAI[m.role] ?? 'unknown',
    content: m.content ?? '',
    tool_call_id: m.tool_call_id ?? undefined,
    tool_calls: isToolCalls(m.tool_calls) ? m.tool_calls : undefined,
    timestamp: m.sent_at != null ? new Date(m.sent_at).getTime() : undefined,
    variable_store: m.variable_store ?? undefined,
  }));
