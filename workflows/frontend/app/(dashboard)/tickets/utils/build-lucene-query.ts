import type { TicketFilter } from '@/app/(dashboard)/dashboard/types';
import type { NumberRange } from '@/app/(dashboard)/tickets/types';

// Frontend environment values → backend enum key names the query-rewriter can resolve
const ENVIRONMENT_TO_LUCENE: Record<string, string> = {
  prod: 'production',
  dev: 'development',
};

// Lucene special characters that require quoting
const LUCENE_SPECIAL = /[+\-&|!(){}[\]^"~*?:\\/]/;

const quoteIfNeeded = (value: string): string => {
  if (!value.includes(' ') && !LUCENE_SPECIAL.test(value)) return value;
  return `"${value.replace(/\\/g, '\\\\').replace(/"/g, '\\"')}"`;
};

const orGroup = (field: string, values: string[]): string => {
  if (values.length === 1) return `${field}:${quoteIfNeeded(values[0])}`;
  return `${field}:(${values.map(quoteIfNeeded).join(' OR ')})`;
};

const isNumberRange = (v: unknown): v is NumberRange =>
  typeof v === 'object' && v !== null && ('gte' in v || 'lte' in v);

export const buildLuceneQuery = (filter: TicketFilter): string => {
  const parts: string[] = [];

  // Medium
  if (filter.ticket_medium != null) {
    parts.push(`medium:${filter.ticket_medium}`);
  }

  // Status
  if (filter.status != null && filter.status.length > 0) {
    parts.push(orGroup('status', filter.status));
  }

  // Agents (by name)
  if (filter.agents != null && filter.agents.length > 0) {
    const names = filter.agents.map((a) => (typeof a === 'string' ? a : a.agent_name));
    parts.push(orGroup('agent_name', names));
  }

  // Sentiments
  if (filter.sentiments != null && filter.sentiments.length > 0) {
    parts.push(orGroup('sentiment', filter.sentiments));
  }

  // Intents
  if (filter.intents != null && filter.intents.length > 0) {
    parts.push(orGroup('intent', filter.intents));
  }

  // Tags
  if (filter.tags != null && filter.tags.length > 0) {
    parts.push(orGroup('tags', filter.tags));
  }

  // Resolution statuses
  if (filter.resolution_statuses != null && filter.resolution_statuses.length > 0) {
    parts.push(orGroup('resolution_status', filter.resolution_statuses));
  }

  // Ticket types
  if (filter.ticket_types != null && filter.ticket_types.length > 0) {
    parts.push(orGroup('ticket_type', filter.ticket_types));
  }

  // Hallucination severity
  if (filter.hallucination_severity != null && filter.hallucination_severity.length > 0) {
    parts.push(orGroup('hallucination_severity', filter.hallucination_severity));
  }

  // Is outbound
  if (filter.is_outbound != null && filter.is_outbound.length > 0) {
    parts.push(`is_outbound:${filter.is_outbound[0]}`);
  }

  // Languages
  if (filter.languages != null && filter.languages.length > 0) {
    parts.push(orGroup('language_code', filter.languages));
  }

  // Environments
  if (filter.environments != null && filter.environments.length > 0) {
    const mapped = filter.environments.map((e) => ENVIRONMENT_TO_LUCENE[e] ?? e);
    parts.push(orGroup('environment', mapped));
  }

  // Agent versions
  if (filter.versions != null && filter.versions.length > 0) {
    parts.push(orGroup('agent_version', filter.versions.map(String)));
  }

  // Repeat sessions
  if (filter.repeat_sessions != null && filter.repeat_sessions.length > 0) {
    parts.push(orGroup('repeat_session', filter.repeat_sessions));
  }

  // Experiment IDs
  if (filter.experiment_ids != null && filter.experiment_ids.length > 0) {
    parts.push(orGroup('experiment_id', filter.experiment_ids));
  }

  // Reasons (disposition_reason)
  if (filter.reasons != null && filter.reasons.length > 0) {
    parts.push(orGroup('disposition_reason', filter.reasons));
  }

  // Groups (email_group)
  if (filter.groups != null && filter.groups.length > 0) {
    parts.push(orGroup('email_group', filter.groups));
  }

  // To numbers
  if (filter.to_numbers != null && filter.to_numbers.length > 0) {
    parts.push(orGroup('to_number', filter.to_numbers));
  }

  // Duration range (filter stores seconds, DB stores call_duration_ms)
  if (filter.duration_range != null) {
    const { min, max } = filter.duration_range;
    if (min > 0) parts.push(`call_duration_ms:>=${min * 1000}`);
    if (max > 0) parts.push(`call_duration_ms:<=${max * 1000}`);
  }

  // Keywords (free text — quoted to prevent Lucene operator injection)
  if (filter.keywords != null && filter.keywords.length > 0) {
    const quoted = filter.keywords.map(quoteIfNeeded);
    parts.push(quoted.length === 1 ? quoted[0] : `(${quoted.join(' AND ')})`);
  }

  // Date range from time_range
  if (filter.time_range?.start_time != null && filter.time_range?.end_time != null) {
    const start = new Date(filter.time_range.start_time).toISOString();
    const end = new Date(filter.time_range.end_time).toISOString();
    parts.push(`created_at:[${start} TO ${end}]`);
  }

  // Custom fields
  if (filter.custom_fields != null) {
    for (const [fieldName, values] of Object.entries(filter.custom_fields)) {
      if (values.length === 0) continue;

      const scalarValues: string[] = [];
      for (const v of values) {
        if (isNumberRange(v)) {
          const lower = v.gte != null ? String(v.gte) : '*';
          const upper = v.lte != null ? String(v.lte) : '*';
          parts.push(`cf.${fieldName}:[${lower} TO ${upper}]`);
        } else {
          scalarValues.push(String(v));
        }
      }

      if (scalarValues.length > 0) {
        parts.push(orGroup(`cf.${fieldName}`, scalarValues));
      }
    }
  }

  return parts.join(' AND ');
};
