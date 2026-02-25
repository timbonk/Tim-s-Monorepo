import { GlobalTicketFilter, TicketFilter, TimeRange } from '@/app/(dashboard)/dashboard/types';
import {
  DEFAULT_GLOBAL_TICKET_FILTER,
  DEFAULT_TICKETS_TABLE_FILTER,
} from '@/app/(dashboard)/dashboard/constants';
import { DateRangeValue } from '@/components/ui/date-range-picker';
import { ActiveTab } from '@/app/(dashboard)/tickets/types';
import { TicketMedium } from '@/app/(dashboard)/dashboard/types';
import { dateRangeLookbackList } from '@/lists/pickers/dateRangeLookbackList';
import dayjs from 'dayjs';
import { durationHoursList } from '@/app/lists/duration_hours_list';
import { durationMinutesList } from '@/app/lists/duration_minutes_list';
import { DEFAULT_TIMEZONE } from '@/utils/constants';

// Validate time range values
export const isValidTimeRange = (timeRange: any) => {
  if (timeRange?.start_time == null || timeRange?.end_time == null || timeRange?.lookback == null)
    return false;

  const validLookbacks = dateRangeLookbackList as DateRangeValue[];
  if (!validLookbacks.includes(timeRange.lookback)) return false;

  const end = dayjs(timeRange.end_time);
  if (!end.isValid()) return false;

  // start_time of 0 is a sentinel used by the "All time" option.
  if (timeRange.start_time === 0) {
    return end.isAfter(dayjs(0)) && end.isBefore(dayjs().add(1, 'day'));
  }

  const start = dayjs(timeRange.start_time);
  const oneYearAgo = dayjs().subtract(4, 'year');

  return (
    start.isValid() &&
    start.isAfter(oneYearAgo) &&
    end.isAfter(start) &&
    end.isBefore(dayjs().add(1, 'day'))
  );
};

// Add helper function to validate durations
const isValidDuration = (min: number, max: number, medium: TicketMedium): boolean => {
  const list = medium === TicketMedium.EMAIL ? durationHoursList : durationMinutesList;
  const validValues = list.map((item) => item.value);
  return validValues.includes(min) && validValues.includes(max) && max >= min;
};

// Dashboard URL Params
export const getDashboardInitialState = () => {
  if (typeof window !== 'undefined') {
    try {
      const params = new URLSearchParams(window.location.search);
      const { filter } = parseDashboardURLParams(params);

      const medium = filter.ticket_medium;
      const timeRange = filter.time_range;

      let isValid = true;

      if (medium && !Object.values(TicketMedium).includes(medium)) {
        isValid = false;
      }

      if (timeRange && !isValidTimeRange(timeRange)) {
        isValid = false;
      }

      if (!isValid) {
        window.history.replaceState({}, '', window.location.pathname);
        return {
          filter: DEFAULT_GLOBAL_TICKET_FILTER,
        };
      }

      return {
        filter: {
          ...DEFAULT_GLOBAL_TICKET_FILTER,
          ...filter,
        },
      };
    } catch (error) {
      window.history.replaceState({}, '', window.location.pathname);
      return {
        filter: DEFAULT_GLOBAL_TICKET_FILTER,
      };
    }
  }
  return {
    filter: DEFAULT_GLOBAL_TICKET_FILTER,
  };
};

export const serializeDashboardFilterToURLParams = (
  filter: GlobalTicketFilter,
): URLSearchParams => {
  const params = new URLSearchParams();

  params.set('medium', filter.ticket_medium);
  params.set('start_time', filter.time_range.start_time.toString());
  params.set('end_time', filter.time_range.end_time.toString());
  if (filter.time_range.lookback) {
    params.set('lookback', filter.time_range.lookback);
  }
  if (filter.time_range.xtd_period) {
    params.set('xtd_period', filter.time_range.xtd_period);
  }
  if (filter.dashboard_view_id) {
    params.set('view', filter.dashboard_view_id);
  }

  return params;
};

export const parseDashboardURLParams = (
  params: URLSearchParams,
): {
  filter: Partial<GlobalTicketFilter>;
} => {
  const filter: Partial<GlobalTicketFilter> = {};

  const medium = params.get('medium');
  if (medium && Object.values(TicketMedium).includes(medium as TicketMedium)) {
    filter.ticket_medium = medium as TicketMedium;
  }

  const view = params.get('view');
  if (view) {
    filter.dashboard_view_id = view;
  }

  if (params.has('start_time') && params.has('end_time') && params.has('lookback')) {
    const xtdParam = params.get('xtd_period');
    const xtd_period =
      xtdParam === 'mtd' || xtdParam === 'qtd' || xtdParam === 'ytd' ? xtdParam : undefined;

    const time_range: TimeRange = {
      start_time: parseInt(params.get('start_time') || '0'),
      end_time: parseInt(params.get('end_time') || '0'),
      lookback: params.get('lookback') as DateRangeValue,
      timezone: DEFAULT_TIMEZONE,
      xtd_period,
    };

    if (isValidTimeRange(time_range)) {
      filter.time_range = time_range;
    }
  }

  return { filter };
};

// Tickets URL Params
export const getTicketsInitialState = () => {
  if (typeof window !== 'undefined') {
    try {
      const params = new URLSearchParams(window.location.search);
      const { filter: ticketsFilter, activeTab } = parseTicketsURLParams(params);
      const { filter: globalFilter } = parseDashboardURLParams(params);

      let isValid = true;

      // Validate using global filter values first, then fall back to tickets filter
      const medium = globalFilter.ticket_medium || ticketsFilter.ticket_medium;
      const timeRange = globalFilter.time_range || ticketsFilter.time_range;

      if (medium && !Object.values(TicketMedium).includes(medium)) {
        isValid = false;
      }

      if (timeRange && !isValidTimeRange(timeRange)) {
        isValid = false;
      }

      if (ticketsFilter.duration_range) {
        const { min, max } = ticketsFilter.duration_range;
        if (!isValidDuration(min, max, medium as TicketMedium)) {
          isValid = false;
        }
      }

      if (!Object.values(ActiveTab).includes(activeTab) || !isValid) {
        if (window.location.pathname.startsWith('/tickets')) {
          window.history.replaceState({}, '', window.location.pathname);
        }
        return {
          filter: DEFAULT_TICKETS_TABLE_FILTER,
          activeTab: ActiveTab.TICKETS,
        };
      }

      // Combine filters, with global taking precedence for medium and time_range
      const combinedFilter = {
        ...DEFAULT_TICKETS_TABLE_FILTER,
        ...ticketsFilter,
        ticket_medium: medium,
        time_range: timeRange,
      };

      return {
        filter: combinedFilter,
        activeTab,
      };
    } catch (error) {
      if (window.location.pathname.startsWith('/tickets')) {
        window.history.replaceState({}, '', window.location.pathname);
      }
      return {
        filter: DEFAULT_TICKETS_TABLE_FILTER,
        activeTab: ActiveTab.TICKETS,
      };
    }
  }
  return {
    filter: DEFAULT_TICKETS_TABLE_FILTER,
    activeTab: ActiveTab.TICKETS,
  };
};

interface SerializeTicketsFilterToURLParamsArgsIface {
  filter: TicketFilter;
  activeTab?: ActiveTab;
  globalFilter?: GlobalTicketFilter;
}

export const serializeTicketsFilterToURLParams = (
  args: SerializeTicketsFilterToURLParamsArgsIface,
): URLSearchParams => {
  const { filter, activeTab, globalFilter } = args;
  const params = new URLSearchParams();

  if (activeTab) {
    params.set('tab', activeTab);
  }

  // Use global filter values if provided, otherwise use filter values
  const medium = globalFilter?.ticket_medium || filter.ticket_medium;
  const timeRange = globalFilter?.time_range || filter.time_range;

  params.set('medium', medium);
  params.set('start_time', timeRange.start_time.toString());
  params.set('end_time', timeRange.end_time.toString());
  if (timeRange.lookback) {
    params.set('lookback', timeRange.lookback);
  }
  if (timeRange.xtd_period) {
    params.set('xtd_period', timeRange.xtd_period);
  }

  // Include tickets-specific params
  if (filter.keywords?.length) params.set('keywords', filter.keywords.join(','));
  if (filter.status?.length) params.set('status', filter.status.join(','));
  if (filter.reasons?.length) params.set('reasons', filter.reasons.join(','));
  // signals removed
  if (filter.tags?.length) params.set('tags', filter.tags.join(','));
  if (filter.agents?.length) {
    params.set(
      'agents',
      filter.agents
        .map((agent) => (typeof agent === 'string' ? agent : agent.agent_name))
        .join(','),
    );
  }
  if (filter.groups?.length) params.set('groups', filter.groups.join(','));
  if (filter.sentiments?.length) params.set('sentiments', filter.sentiments.join(','));
  if (filter.languages?.length) params.set('languages', filter.languages.join(','));
  if (filter.resolution_statuses?.length)
    params.set('resolution_statuses', filter.resolution_statuses.join(','));
  if (filter.experiment_ids?.length) params.set('experiment_ids', filter.experiment_ids.join(','));
  if (filter.versions?.length) params.set('versions', filter.versions.join(','));
  if (filter.intents?.length) params.set('intents', filter.intents.join(','));
  if (filter.to_numbers?.length) params.set('to_numbers', filter.to_numbers.join(','));
  if (filter.api_names?.length) params.set('api_names', filter.api_names.join(','));
  if (filter.api_statuses?.length) params.set('api_statuses', filter.api_statuses.join(','));
  if (filter.hallucination_severity?.length)
    params.set('hallucination_severity', filter.hallucination_severity.join(','));
  if (filter.ticket_types?.length) params.set('ticket_types', filter.ticket_types.join(','));
  if (filter.sms_success?.length) params.set('sms_success', filter.sms_success.join(','));
  if (filter.repeat_sessions?.length)
    params.set('repeat_sessions', filter.repeat_sessions.join(','));
  if (filter.dwr_results?.length) params.set('dwr_results', filter.dwr_results.join(','));
  if (filter.dwr_capture_methods?.length)
    params.set('dwr_capture_methods', filter.dwr_capture_methods.join(','));
  if (filter.has_human_transcript !== undefined) {
    params.set('has_human_transcript', String(filter.has_human_transcript));
  }

  if (filter.duration_range?.max > 0) {
    params.set('duration_min', filter.duration_range.min.toString());
    params.set('duration_max', filter.duration_range.max.toString());
  }

  if (filter.page) {
    params.set('page', filter.page.toString());
  }

  // Add view parameter if it exists in the URL (safe for SSR)
  if (typeof window !== 'undefined') {
    const currentParams = new URLSearchParams(window.location.search);
    const view = currentParams.get('view');
    if (view) {
      params.set('view', view);
    }
  }

  return params;
};

export const parseTicketsURLParams = (
  params: URLSearchParams,
): {
  filter: Partial<TicketFilter>;
  activeTab: ActiveTab;
} => {
  const tabValue = params.get('tab') || ActiveTab.TICKETS;
  const activeTab = tabValue as ActiveTab;

  const filter: Partial<TicketFilter> = {};

  // Parse global filter params
  const medium = params.get('medium');
  if (medium && Object.values(TicketMedium).includes(medium as TicketMedium)) {
    filter.ticket_medium = medium as TicketMedium;
  }

  if (params.has('start_time') && params.has('end_time') && params.has('lookback')) {
    const xtdParam = params.get('xtd_period');
    const xtd_period =
      xtdParam === 'mtd' || xtdParam === 'qtd' || xtdParam === 'ytd' ? xtdParam : undefined;

    const time_range: TimeRange = {
      start_time: parseInt(params.get('start_time') || '0'),
      end_time: parseInt(params.get('end_time') || '0'),
      lookback: params.get('lookback') as DateRangeValue,
      timezone: DEFAULT_TIMEZONE,
      xtd_period,
    };

    if (isValidTimeRange(time_range)) {
      filter.time_range = time_range;
    }
  }

  // Parse tickets-specific params
  const keywords = params.get('keywords')?.split(',').filter(Boolean);
  if (keywords?.length) filter.keywords = keywords;

  const status = params.get('status')?.split(',').filter(Boolean);
  if (status?.length) filter.status = status;

  const reasons = params.get('reasons')?.split(',').filter(Boolean);
  if (reasons?.length) filter.reasons = reasons;

  // signals removed

  const tags = params.get('tags')?.split(',').filter(Boolean);
  if (tags?.length) filter.tags = tags;

  const agents = params.get('agents')?.split(',').filter(Boolean);
  if (agents?.length) {
    filter.agents = agents.map((agentName) => ({
      agent_id: '',
      agent_name: agentName,
    }));
  }

  const groups = params.get('groups')?.split(',').filter(Boolean);
  if (groups?.length) filter.groups = groups;

  const sentiments = params.get('sentiments')?.split(',').filter(Boolean);
  if (sentiments?.length) filter.sentiments = sentiments;

  const languages = params.get('languages')?.split(',').filter(Boolean);
  if (languages?.length) filter.languages = languages;

  const resolutionStatuses = params.get('resolution_statuses')?.split(',').filter(Boolean);
  if (resolutionStatuses?.length) filter.resolution_statuses = resolutionStatuses;

  const experimentIds = params.get('experiment_ids')?.split(',').filter(Boolean);
  if (experimentIds?.length) filter.experiment_ids = experimentIds;

  const versions = params.get('versions')?.split(',').filter(Boolean).map(Number);
  if (versions?.length) filter.versions = versions;

  const intents = params.get('intents')?.split(',').filter(Boolean);
  if (intents?.length) filter.intents = intents;

  const toNumbers = params.get('to_numbers')?.split(',').filter(Boolean);
  if (toNumbers?.length) filter.to_numbers = toNumbers;

  const apiNames = params.get('api_names')?.split(',').filter(Boolean);
  if (apiNames?.length) filter.api_names = apiNames;

  const apiStatuses = params.get('api_statuses')?.split(',').filter(Boolean);
  if (apiStatuses?.length) filter.api_statuses = apiStatuses;

  const hallucinationSeverity = params.get('hallucination_severity')?.split(',').filter(Boolean);
  if (hallucinationSeverity?.length) filter.hallucination_severity = hallucinationSeverity;

  const ticketTypes = params.get('ticket_types')?.split(',').filter(Boolean);
  if (ticketTypes?.length) filter.ticket_types = ticketTypes;

  const smsSuccess = params.get('sms_success')?.split(',').filter(Boolean);
  if (smsSuccess?.length) filter.sms_success = smsSuccess;

  const repeatSessions = params.get('repeat_sessions')?.split(',').filter(Boolean);
  if (repeatSessions?.length) filter.repeat_sessions = repeatSessions;

  const dwrResults = params.get('dwr_results')?.split(',').filter(Boolean);
  if (dwrResults?.length) filter.dwr_results = dwrResults;

  const dwrCaptureMethods = params.get('dwr_capture_methods')?.split(',').filter(Boolean);
  if (dwrCaptureMethods?.length) filter.dwr_capture_methods = dwrCaptureMethods;

  const hasHumanTranscriptParam = params.get('has_human_transcript');
  if (hasHumanTranscriptParam === 'true') {
    filter.has_human_transcript = true;
  } else if (hasHumanTranscriptParam === 'false') {
    filter.has_human_transcript = false;
  }

  const durationMin = parseInt(params.get('duration_min') || '0');
  const durationMax = parseInt(params.get('duration_max') || '0');
  if (durationMax > 0) {
    filter.duration_range = { min: durationMin, max: durationMax };
  }

  const page = parseInt(params.get('page') || '1');
  if (page > 0) filter.page = page;

  return { filter, activeTab };
};
