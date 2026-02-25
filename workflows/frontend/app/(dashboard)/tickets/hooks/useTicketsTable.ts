import { useAtom, useSetAtom } from 'jotai';
import { ChatTicket, VoiceTicket, EmailTicket, AgentNameOption, NumberRange } from '../types';
import { TicketFilter } from '../../dashboard/types';
import { Filters } from '../types';
import { useSearchParams, useRouter } from 'next/navigation';
import { useState, useCallback } from 'react';
import { selectedTicketAtom, ticketsTicketFilterAtom } from '@/jotai/tickets';
import { DEFAULT_TICKET_FILTER } from '../constants';
import { globalTicketFilterAtom } from '@/jotai/dashboard';

export const useTickets = () => {
  const router = useRouter();
  const searchParams = useSearchParams();

  const [ticketFilter, setTicketFilter] = useAtom(ticketsTicketFilterAtom);
  const setGlobalTicketFilter = useSetAtom(globalTicketFilterAtom);

  const [isLoadingMore, setIsLoadingMore] = useState(false);
  const [pagination, setPagination] = useState({
    has_next: false,
    has_previous: false,
    items_per_page: 5,
    page: 1,
    total: 0,
    total_pages: 1,
  });
  const [selectedTicket, setSelectedTicket] = useAtom<
    ChatTicket | VoiceTicket | EmailTicket | null
  >(selectedTicketAtom);
  const [isSheetOpen, setIsSheetOpen] = useState(false);
  const [openDropdown, setOpenDropdown] = useState<string | null>(null);

  const [filters, setFilters] = useState<Filters>({
    unique_agents: [],
    unique_ticket_type: [],
    unique_status: [],
    unique_resolution_statuses: [],
    unique_experiments: [],
    unique_versions: [],
    unique_reason: [],
    unique_groups: [],
    unique_sentiments: [],
    unique_tags: [],
    unique_api_names: [],
    unique_intents: [],
    unique_sub_intents: [],
    unique_api_statuses: [],
    unique_to_numbers: [],
    unique_repeat_sessions: [],
    unique_sms_success: [],
    unique_hallucination_severity: [],
    unique_languages: [],
    unique_environments: [],
    unique_dwr_results: [],
    unique_dwr_capture_methods: [],
    duration_ranges: [],
  });

  const updateUrlParams = useCallback(
    (preserveTicketIds = false) => {
      const params = new URLSearchParams(searchParams.toString());
      params.delete('keywords');

      // If not preserving ticket IDs, remove them
      if (!preserveTicketIds) {
        params.delete('call_id');
        params.delete('conversation_id');
      }

      window.history.replaceState({}, '', `?${params.toString()}`);
    },
    [searchParams],
  );

  const handlePageChange = useCallback(
    (page: number) => {
      setIsLoadingMore(true);
      const newFilter = { ...ticketFilter, page };
      setTicketFilter(newFilter);
    },
    [ticketFilter],
  );

  const handleTicketTypeChange = useCallback(
    (medium: string) => {
      setIsLoadingMore(true);

      // Clear URL params and only set the medium
      const params = new URLSearchParams();
      params.set('medium', medium);
      router.push(`?${params.toString()}`, { scroll: false });

      setTicketFilter(DEFAULT_TICKET_FILTER);
    },
    [router, ticketFilter],
  );

  const handleRowClick = useCallback((ticket: ChatTicket | VoiceTicket | EmailTicket) => {
    setSelectedTicket(ticket);
    setIsSheetOpen(true);
  }, []);

  const handleDropdownOpen = useCallback((dropdownName: string) => {
    setOpenDropdown(dropdownName);
  }, []);

  const handleDropdownClose = useCallback(() => {
    setOpenDropdown(null);
  }, []);

  const handleRowsPerPageChange = (value: number) => {
    setPagination((prev) => ({
      ...prev,
      items_per_page: value,
    }));
  };

  // Filter handlers
  const handleFilterChange = useCallback(
    (
      filterType:
        | 'ticket_types'
        | 'status'
        | 'resolution_statuses'
        | 'experiment_ids'
        | 'versions'
        | 'groups'
        | 'reasons'
        | 'sentiments'
        | 'intents'
        | 'sub_intents'
        | 'tags'
        | 'to_numbers'
        | 'agent_ids'
        | 'agents'
        | 'api_names'
        | 'api_statuses'
        | 'repeat_sessions'
        | 'sms_success'
        | 'hallucination_severity'
        | 'languages'
        | 'environments'
        | 'dwr_results'
        | 'dwr_capture_methods'
        | 'duration_range',
      value: string | { min: number; max: number } | AgentNameOption,
    ) => {
      setIsLoadingMore(true);

      // Use requestAnimationFrame to ensure we're not in the middle of a render cycle
      requestAnimationFrame(() => {
        setTicketFilter((prev) => {
          const updatedFilters = { ...prev };

          updatedFilters.page = 1;

          // Handle different filter types
          if (filterType === 'duration_range') {
            updatedFilters.duration_range = value as { min: number; max: number };
          } else if (filterType === 'environments') {
            const envValue = value as string;
            if (!updatedFilters.environments) {
              updatedFilters.environments = [];
            }
            const exists = (updatedFilters.environments as string[]).includes(envValue);
            updatedFilters.environments = exists
              ? (updatedFilters.environments as string[]).filter((e) => e !== envValue)
              : [...(updatedFilters.environments as string[]), envValue];
          } else if (filterType === 'agents') {
            // Special handling for agents
            const agentValue = value as AgentNameOption;

            // Initialize as empty array if undefined
            if (!updatedFilters.agents) {
              updatedFilters.agents = [];
            }

            // Check if the agent is already in the array
            const existingIndex = updatedFilters.agents.findIndex(
              (item) => item.agent_id === agentValue.agent_id,
            );

            if (existingIndex >= 0) {
              // Remove if already exists
              updatedFilters.agents = updatedFilters.agents.filter(
                (_, index) => index !== existingIndex,
              );
            } else {
              // Add if doesn't exist - ensure we're not adding agents with empty IDs
              if (agentValue.agent_id) {
                updatedFilters.agents = [...(updatedFilters.agents || []), agentValue];
              }
            }
          } else {
            // Existing array handling logic for other filter types
            const arrayValue = value as string;

            // Initialize as empty array if undefined
            if (!updatedFilters[filterType]) {
              updatedFilters[filterType] = [];
            }

            // Special handling for versions
            if (filterType === 'versions') {
              const versionValue = Number(arrayValue);
              if (updatedFilters.versions?.includes(versionValue)) {
                updatedFilters.versions = updatedFilters.versions.filter(
                  (item) => item !== versionValue,
                );
              } else {
                updatedFilters.versions = [...(updatedFilters.versions || []), versionValue];
              }
            } else {
              if (updatedFilters[filterType]?.includes(arrayValue)) {
                updatedFilters[filterType] = updatedFilters[filterType].filter(
                  (item) => item !== arrayValue,
                );
              } else {
                updatedFilters[filterType] = [...(updatedFilters[filterType] || []), arrayValue];
              }
            }
          }

          // Only update URL if we're not in the middle of resolving agents
          if (
            filterType !== 'agents' ||
            (filterType === 'agents' && (value as AgentNameOption).agent_id)
          ) {
            // Delay URL update to next tick
            setTimeout(() => updateUrlParams(true), 0);
          }

          return updatedFilters;
        });
      });
    },
    [updateUrlParams],
  );

  const handleSelectAll = (
    filterType:
      | 'ticket_types'
      | 'status'
      | 'resolution_statuses'
      | 'experiment_ids'
      | 'versions'
      | 'groups'
      | 'reasons'
      | 'sentiments'
      | 'intents'
      | 'sub_intents'
      | 'tags'
      | 'to_numbers'
      | 'repeat_sessions'
      | 'agent_ids'
      | 'agents'
      | 'api_names'
      | 'api_statuses'
      | 'hallucination_severity'
      | 'languages'
      | 'sms_success'
      | 'dwr_results'
      | 'dwr_capture_methods'
      | 'environments',
    values: string[] | AgentNameOption[],
  ) => {
    setIsLoadingMore(true);
    const newFilter = {
      ...ticketFilter,
      [filterType]: values,
      page: 1,
    };
    // Preserve ticket IDs when changing filters to prevent auto-opening
    updateUrlParams(true);
    setTicketFilter(newFilter);
  };

  const handleSelectAllReasons = useCallback(
    (selected: boolean) => {
      setIsLoadingMore(true);
      const allReasons = filters.unique_reason || [];
      const newFilter = {
        ...ticketFilter,
        reasons: selected ? allReasons : [],
        page: 1,
      };
      // Preserve ticket IDs when changing filters to prevent auto-opening
      updateUrlParams(true);
      setTicketFilter(newFilter);
    },
    [filters.unique_reason, ticketFilter],
  );

  const handleCustomFieldFilterChange = useCallback(
    (customFieldId: string, values: (boolean | number | string | NumberRange)[]) => {
      setIsLoadingMore(true);
      requestAnimationFrame(() => {
        setTicketFilter((prev) => {
          const updatedFilters: TicketFilter = { ...prev, page: 1 };
          const currentCustomFields: Record<string, (boolean | number | string | NumberRange)[]> =
            updatedFilters.custom_fields ?? {};

          if (values.length === 0) {
            const { [customFieldId]: _removed, ...rest } = currentCustomFields;
            updatedFilters.custom_fields = rest;
          } else {
            updatedFilters.custom_fields = {
              ...currentCustomFields,
              [customFieldId]: values,
            };
          }

          updateUrlParams(true);
          return updatedFilters;
        });
      });
    },
    [updateUrlParams],
  );

  const handleFilterTicketsTableFromMetric = async (payload: Record<string, any>) => {
    setIsLoadingMore(true);

    // First update the global filter
    setGlobalTicketFilter((prevState) => ({
      ...prevState,
      time_range: payload.time_range
        ? {
            ...prevState.time_range,
            ...payload.time_range,
          }
        : prevState.time_range,
      selected_agent_template_id:
        payload.selected_agent_template_id || prevState.selected_agent_template_id,
      agent_versions: payload.agent_versions || prevState.agent_versions,
    }));

    // Then update the ticket filter
    const newFilter = {
      ...DEFAULT_TICKET_FILTER,
      time_range: payload.time_range ? payload.time_range : ticketFilter.time_range,
      ticket_medium: ticketFilter.ticket_medium,
      page: 1,
      ...payload,
    } as TicketFilter;

    // Update the ticket filter first
    setTicketFilter(newFilter);

    // Use requestAnimationFrame to ensure state updates are processed
    requestAnimationFrame(() => {
      // Update URL params with the new filter
      updateUrlParams(true);

      // Navigate to tickets page
      router.push('/tickets');
    });
  };

  return {
    // State
    ticketFilter,
    pagination,
    isLoadingMore,
    openDropdown,
    isSheetOpen,
    filters,

    // Setters
    setIsSheetOpen,

    // Handlers
    handlePageChange,
    handleTicketTypeChange,
    handleRowClick,
    handleDropdownOpen,
    handleDropdownClose,
    handleRowsPerPageChange,
    handleFilterChange,
    handleSelectAll,
    handleSelectAllReasons,
    handleCustomFieldFilterChange,

    handleFilterTicketsTableFromMetric,
  };
};
