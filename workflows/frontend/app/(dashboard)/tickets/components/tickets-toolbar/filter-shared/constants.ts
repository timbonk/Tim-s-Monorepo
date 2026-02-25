import { DWRResult, DWRCaptureMethod } from '../../../types';
import type { AgentNameOption, ExperimentOption } from '../../../types';
import type { FilterSection } from './types';
import {
  stringArrayHandler,
  mappedEnumHandler,
  booleanArrayHandler,
  singleBooleanHandler,
  objectArrayHandler,
  idReferenceHandler,
  numberArrayHandler,
  rangeHandler,
  RESOLUTION_SORT,
  SENTIMENT_SORT,
} from './filterHandlers';

/** Converts a snake_case identifier (e.g. "not_applicable") to title-case display text ("Not Applicable"). */
export function formatLabel(value: string): string {
  return value
    .split('_')
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1).toLowerCase())
    .join(' ');
}

export const FILTER_SECTIONS: FilterSection[] = [
  {
    label: 'BY SESSION OVERVIEW',
    categories: [
      {
        id: 'environment',
        label: 'Environment',
        filterKey: 'environments',
        handler: stringArrayHandler({
          filterKey: 'environments',
          optionsKey: 'unique_environments',
        }),
      },
      {
        id: 'ticket_types',
        label: 'Ticket types',
        filterKey: 'ticket_types',
        handler: stringArrayHandler({
          filterKey: 'ticket_types',
          optionsKey: 'unique_ticket_type',
        }),
      },
      {
        id: 'resolution',
        label: 'Resolution',
        filterKey: 'resolution_statuses',
        handler: stringArrayHandler({
          filterKey: 'resolution_statuses',
          optionsKey: 'unique_resolution_statuses',
          sort: RESOLUTION_SORT,
        }),
      },
      {
        id: 'sentiment',
        label: 'Sentiment',
        filterKey: 'sentiments',
        handler: stringArrayHandler({
          filterKey: 'sentiments',
          optionsKey: 'unique_sentiments',
          sort: SENTIMENT_SORT,
        }),
      },
      {
        id: 'intents',
        label: 'Intents',
        filterKey: 'intents',
        handler: stringArrayHandler({ filterKey: 'intents', optionsKey: 'unique_intents' }),
      },
      {
        id: 'sub_intents',
        label: 'Sub intents',
        filterKey: 'sub_intents',
        handler: stringArrayHandler({ filterKey: 'sub_intents', optionsKey: 'unique_sub_intents' }),
      },
      {
        id: 'tags',
        label: 'Tags',
        filterKey: 'tags',
        handler: stringArrayHandler({ filterKey: 'tags', optionsKey: 'unique_tags' }),
      },
      {
        id: 'reason',
        label: 'Reason',
        filterKey: 'reasons',
        handler: stringArrayHandler({ filterKey: 'reasons', optionsKey: 'unique_reason' }),
      },
      {
        id: 'group',
        label: 'Group',
        filterKey: 'groups',
        handler: stringArrayHandler({ filterKey: 'groups', optionsKey: 'unique_groups' }),
      },
      {
        id: 'languages',
        label: 'Languages',
        filterKey: 'languages',
        handler: stringArrayHandler({ filterKey: 'languages', optionsKey: 'unique_languages' }),
      },
    ],
  },
  {
    label: 'BY AGENT & CHANNEL',
    categories: [
      {
        id: 'agent',
        label: 'Agent',
        filterKey: 'agents',
        handler: objectArrayHandler<AgentNameOption>({
          filterKey: 'agents',
          optionsKey: 'unique_agents',
          displayField: 'agent_name',
        }),
      },
      {
        id: 'agent_phone',
        label: 'Agent phone',
        filterKey: 'to_numbers',
        handler: stringArrayHandler({ filterKey: 'to_numbers', optionsKey: 'unique_to_numbers' }),
      },
      {
        id: 'direction',
        label: 'Direction',
        filterKey: 'is_outbound',
        handler: booleanArrayHandler({
          filterKey: 'is_outbound',
          trueLabel: 'Outbound',
          falseLabel: 'Inbound',
        }),
      },
    ],
  },
  {
    label: 'BY MODEL & VERSION',
    categories: [
      {
        id: 'experiment',
        label: 'Experiment',
        filterKey: 'experiment_ids',
        handler: idReferenceHandler<ExperimentOption>({
          filterKey: 'experiment_ids',
          optionsKey: 'unique_experiments',
          idField: 'experiment_id',
          nameField: 'experiment_name',
        }),
      },
      {
        id: 'version',
        label: 'Version',
        filterKey: 'versions',
        handler: numberArrayHandler({
          filterKey: 'versions',
          optionsKey: 'unique_versions',
          sort: (a, b) => Number(b) - Number(a),
        }),
      },
      {
        id: 'apis',
        label: 'APIs',
        filterKey: 'api_names',
        handler: stringArrayHandler({ filterKey: 'api_names', optionsKey: 'unique_api_names' }),
      },
      {
        id: 'api_results',
        label: 'API results',
        filterKey: 'api_statuses',
        handler: stringArrayHandler({
          filterKey: 'api_statuses',
          optionsKey: 'unique_api_statuses',
        }),
      },
    ],
  },
  {
    label: 'OUTCOMES & COMPLIANCE',
    categories: [
      {
        id: 'call_status',
        label: 'Call status',
        filterKey: 'status',
        handler: stringArrayHandler({ filterKey: 'status', optionsKey: 'unique_status' }),
      },
      {
        id: 'repeat_sessions',
        label: 'Repeat sessions',
        filterKey: 'repeat_sessions',
        handler: stringArrayHandler({
          filterKey: 'repeat_sessions',
          optionsKey: 'unique_repeat_sessions',
        }),
      },
      {
        id: 'sms_success',
        label: 'SMS success',
        filterKey: 'sms_success',
        handler: stringArrayHandler({ filterKey: 'sms_success', optionsKey: 'unique_sms_success' }),
      },
      {
        id: 'hallucination',
        label: 'Hallucination level',
        filterKey: 'hallucination_severity',
        handler: stringArrayHandler({
          filterKey: 'hallucination_severity',
          optionsKey: 'unique_hallucination_severity',
        }),
      },
      {
        id: 'dwr_result',
        label: 'DWR result',
        filterKey: 'dwr_results',
        handler: mappedEnumHandler({
          filterKey: 'dwr_results',
          displayToStored: {
            Resolved: DWRResult.YES,
            Unresolved: DWRResult.NO,
            Unclear: DWRResult.UNCLEAR,
          },
        }),
      },
      {
        id: 'dwr_type',
        label: 'DWR type',
        filterKey: 'dwr_capture_methods',
        handler: mappedEnumHandler({
          filterKey: 'dwr_capture_methods',
          displayToStored: {
            Voice: DWRCaptureMethod.VOICE,
            SMS: DWRCaptureMethod.SMS,
          },
        }),
      },
      {
        id: 'human_transcript',
        label: 'Human transcript',
        filterKey: 'has_human_transcript',
        handler: singleBooleanHandler({
          filterKey: 'has_human_transcript',
          trueLabel: 'Has human transcript',
          falseLabel: 'No human transcript',
        }),
      },
    ],
  },
  {
    label: 'TIMING',
    categories: [
      {
        id: 'duration',
        label: 'Duration',
        filterKey: 'duration_range',
        handler: rangeHandler(),
      },
    ],
  },
];
