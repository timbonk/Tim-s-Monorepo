'use client';

import { MultiSelectDropdown } from '@/components/ui/MultiSelectDropdownMenu';
import FilterDropdown from '@/components/ui/FilterDropdown';
import { CheckCircle, XCircle, HelpCircle, Phone, MessageSquare } from 'lucide-react';
import {
  resetTicketsFilterAtom,
  ticketsTicketFilterAtom,
  selectedViewIdSyncAtom,
} from '@/jotai/tickets';
import { useAtom, useAtomValue, useSetAtom } from 'jotai';
import { useFilters, useTicketTypes, useTickets as useTicketsQuery } from '../../../page.state';
import FilterDropdownRange from '@/components/ui/FilterDropdownRange';
import { durationHoursList } from '@/app/lists/duration_hours_list';
import { durationMinutesList } from '@/app/lists/duration_minutes_list';
import { Button } from '@/components/ui/button';
import { BodySmall } from '@/components/typography/brand';
import {
  DropdownMenu,
  DropdownMenuTrigger,
  DropdownMenuContent,
} from '@/components/ui/dropdown-menu';
import * as DropdownMenuPrimitive from '@radix-ui/react-dropdown-menu';
import { useTickets } from '../../../hooks/useTicketsTable';
import { FilterPanel } from '@/components/ui/filter-panel';
import { Skeleton } from '@/components/ui/skeleton';
import React, { useCallback, useEffect, useMemo } from 'react';
import useIsUserInGiga from '@/hooks/auth/useIsGigaEmployee';
import { globalTicketFilterAtom } from '@/jotai/dashboard';
import { orgConfigsAtom } from '@/jotai/auth';
import {
  TicketMedium,
  ExperimentOption,
  TicketsTableView,
  TicketsTableViewFilter,
  DWRResult,
  DWRCaptureMethod,
  Environment,
  CustomFieldFilterMode,
  NumberRange,
} from '../../../types';
import { CustomFieldType } from '@/app/(dashboard)/custom_fields/types';
import { stringToSentenceCase } from '@/lib/strings/stringToSentenceCase';
import { Input } from '@/components/ui/input';
import { Checkbox } from '@/components/ui/checkbox';

export const FilterPanelComponent = () => {
  const [ticketFilter, setTicketFilter] = useAtom(ticketsTicketFilterAtom);
  const globalTicketFilter = useAtomValue(globalTicketFilterAtom);
  const resetTicketFilter = useSetAtom(resetTicketsFilterAtom);
  const selectedTicketsTableViewId = useAtomValue(selectedViewIdSyncAtom);
  const orgConfigs = useAtomValue(orgConfigsAtom);
  const isInGiga = useIsUserInGiga();

  const { isLoading } = useTicketsQuery();
  const { data: ticketTypes } = useTicketTypes();

  const {
    openDropdown,
    handleFilterChange,
    handleSelectAllReasons,
    handleDropdownOpen,
    handleDropdownClose,
    handleSelectAll,
    handleCustomFieldFilterChange,
  } = useTickets();

  const { data: filters, isLoading: isFiltersLoading } = useFilters();

  const customFieldFilterNodes = useCustomFieldsMemo(
    filters,
    { custom_fields: ticketFilter.custom_fields },
    openDropdown,
    handleDropdownOpen,
    handleDropdownClose,
    isFiltersLoading,
    handleCustomFieldFilterChange,
  );

  // Get the selected view and its filters
  const selectedView = useMemo(() => {
    if (!selectedTicketsTableViewId || !orgConfigs?.tickets_table_views) return null;

    return orgConfigs.tickets_table_views.find(
      (view: TicketsTableView) =>
        view.id === selectedTicketsTableViewId &&
        view.ticket_medium === globalTicketFilter.ticket_medium,
    );
  }, [
    selectedTicketsTableViewId,
    orgConfigs?.tickets_table_views,
    globalTicketFilter.ticket_medium,
  ]);

  // Create a set of fields that are filtered by the selected view
  const viewFilterFields = useMemo(() => {
    if (!selectedView?.filters) return new Set<string>();
    return new Set(selectedView.filters.map((filter: TicketsTableViewFilter) => filter.field));
  }, [selectedView?.filters]);

  // Function to check if a filter field should be hidden
  const shouldHideFilter = (fieldName: string): boolean => {
    return viewFilterFields.has(fieldName);
  };

  const ticketTypeOptions =
    ticketTypes?.map((item) => ({ label: item.name, value: item.name })) || [];

  // Calculate the number of active filters (excluding date and medium)
  const activeFilterCount = [
    ...((ticketFilter.ticket_types?.length || 0) > 0 ? [1] : []),
    ...((ticketFilter.status?.length || 0) > 0 ? [1] : []),
    ...((ticketFilter.resolution_statuses?.length || 0) > 0 ? [1] : []),
    ...((ticketFilter.agents?.length || 0) > 0 ? [1] : []),
    ...((ticketFilter.experiment_ids?.length || 0) > 0 ? [1] : []),
    ...((ticketFilter.versions?.length || 0) > 0 ? [1] : []),
    ...((ticketFilter.groups?.length || 0) > 0 ? [1] : []),
    ...((ticketFilter.reasons?.length || 0) > 0 ? [1] : []),
    ...((ticketFilter.sentiments?.length || 0) > 0 ? [1] : []),
    // signals removed
    ...((ticketFilter.intents?.length || 0) > 0 ? [1] : []),
    ...((ticketFilter.sub_intents?.length || 0) > 0 ? [1] : []),
    ...((ticketFilter.tags?.length || 0) > 0 ? [1] : []),
    ...((ticketFilter.to_numbers?.length || 0) > 0 ? [1] : []),
    ...((ticketFilter.api_names?.length || 0) > 0 ? [1] : []),
    ...((ticketFilter.api_statuses?.length || 0) > 0 ? [1] : []),
    ...((ticketFilter.repeat_sessions?.length || 0) > 0 ? [1] : []),
    ...((ticketFilter.sms_success?.length || 0) > 0 ? [1] : []),
    ...((ticketFilter.hallucination_severity?.length || 0) > 0 ? [1] : []),
    ...((ticketFilter.languages?.length || 0) > 0 ? [1] : []),
    ...(ticketFilter.environments?.length ? [1] : []),
    ...((ticketFilter.dwr_results?.length || 0) > 0 ? [1] : []),
    ...((ticketFilter.dwr_capture_methods?.length || 0) > 0 ? [1] : []),
    ...(ticketFilter.has_human_transcript !== undefined ? [1] : []),
    ...((ticketFilter.is_outbound?.length || 0) > 0 ? [1] : []),
    ...(ticketFilter.duration_range.min !== 0 && ticketFilter.duration_range.max !== 0 ? [1] : []),
    ...(Object.keys(ticketFilter.custom_fields ?? {}).length > 0 ? [1] : []),
    // Atlas filter: count as active filter when additional_conversation_ids is set
    ...(ticketFilter.additional_conversation_ids?.length ? [1] : []),
  ].length;

  // Add this at the top level, not inside useEffect
  const hasUpdatedRef = React.useRef(false);

  // Get selected agent IDs for the dropdown
  const selectedAgentIds = React.useMemo(() => {
    // Only include agents with valid IDs
    return (ticketFilter.agents || [])
      .filter((agent) => agent.agent_id)
      .map((agent) => agent.agent_id);
  }, [ticketFilter.agents]);

  useEffect(() => {
    // Only run this when we have filter data and agents in the ticketFilter
    // and haven't already done this update for the current filter
    if (filters?.unique_agents?.length && ticketFilter.agents?.length && !hasUpdatedRef.current) {
      // Check if any agents have empty agent_id
      const hasEmptyAgentIds = ticketFilter.agents.some((agent) => !agent.agent_id);

      if (hasEmptyAgentIds) {
        // Create a map of agent names to full agent objects
        const agentNameMap = new Map(
          filters.unique_agents.map((agent) => [agent.agent_name.toLowerCase(), agent]),
        );

        // Try to match agents by name and replace with full agent objects
        const resolvedAgents = ticketFilter.agents.map((agent) => {
          // If agent already has an ID, keep it as is
          if (agent.agent_id) return agent;

          // Try to find the agent by name (case insensitive)
          const fullAgent = agent.agent_name && agentNameMap.get(agent.agent_name.toLowerCase());
          return fullAgent || agent; // Return the matched agent or keep original
        });

        // Filter out any agents that couldn't be resolved
        const validAgents = resolvedAgents.filter((agent) => agent.agent_id);

        // Only update if we have changes
        if (validAgents.length !== ticketFilter.agents.length || hasEmptyAgentIds) {
          // Mark that we've done this update
          hasUpdatedRef.current = true;

          // Use setTimeout to break the React render cycle
          setTimeout(() => {
            setTicketFilter((prev) => ({
              ...prev,
              agents: validAgents,
            }));
          }, 0);
        }
      }
    }

    // Reset when the component unmounts or when filters.unique_agents changes
    return () => {
      hasUpdatedRef.current = false;
    };
  }, [filters?.unique_agents, ticketFilter.agents]); // Include ticketFilter.agents for proper dependency tracking

  return (
    <FilterPanel activeFilterCount={activeFilterCount} resetTicketFilter={resetTicketFilter}>
      <div className="grid w-full gap-2 [&_.filter-dropdown-container>div]:w-full [&_.filter-dropdown-container>button]:w-full">
        {/* Loading state when filters are loading and no filter data yet */}
        {isFiltersLoading && !filters && (
          <div className="flex flex-col gap-2 w-56">
            <Skeleton className="h-8 w-full rounded-md bg-skeleton animate-pulse" />
            <Skeleton className="h-8 w-full rounded-md bg-skeleton animate-pulse" />
            <Skeleton className="h-8 w-full rounded-md bg-skeleton animate-pulse" />
          </div>
        )}
        {/* For Email - Postman */}
        {filters?.unique_ticket_type &&
          filters.unique_ticket_type?.length > 0 &&
          !shouldHideFilter('ticket_types') && (
            <div className="w-56 filter-dropdown-container">
              <FilterDropdown
                label="Ticket types"
                options={filters?.unique_ticket_type || []}
                selectedOptions={ticketFilter.ticket_types || []}
                onOptionToggle={(ticket_type) => handleFilterChange('ticket_types', ticket_type)}
                allowMultiple={true}
                selectAllOption={true}
                onSelectAllToggle={(checked) =>
                  handleSelectAll('ticket_types', checked ? filters?.unique_ticket_type || [] : [])
                }
                openDropdown={openDropdown}
                handleDropdownOpen={handleDropdownOpen}
                handleDropdownClose={handleDropdownClose}
                loading={isFiltersLoading}
              />
            </div>
          )}
        {filters?.unique_environments &&
          filters.unique_environments?.length > 0 &&
          !shouldHideFilter('environments') && (
            <div className="w-56 filter-dropdown-container">
              <FilterDropdown
                label="Environment"
                options={(filters.unique_environments || []).map((env) => ({
                  label:
                    env === Environment.DEV
                      ? 'Test'
                      : env === Environment.PROD
                        ? 'Live'
                        : env === Environment.HUMAN_AGENT
                          ? 'Human'
                          : env,
                  value: env,
                }))}
                selectedOptions={ticketFilter.environments || []}
                onOptionToggle={(env) => handleFilterChange('environments', env)}
                allowMultiple={true}
                selectAllOption={true}
                onSelectAllToggle={(checked) =>
                  handleSelectAll('environments', checked ? filters.unique_environments || [] : [])
                }
                openDropdown={openDropdown}
                handleDropdownOpen={handleDropdownOpen}
                handleDropdownClose={handleDropdownClose}
                loading={isFiltersLoading}
                showSelectedValue={true}
                showSearch={false}
              />
            </div>
          )}
        {filters?.unique_status &&
          filters.unique_status?.length > 0 &&
          !shouldHideFilter('status') && (
            <div className="w-56 filter-dropdown-container">
              <FilterDropdown
                label={`${globalTicketFilter.ticket_medium === TicketMedium.VOICE ? 'Call' : 'Conversation'} status (Deprecated)`}
                options={filters.unique_status || []}
                selectedOptions={ticketFilter.status || []}
                onOptionToggle={(status) => handleFilterChange('status', status)}
                allowMultiple={true}
                selectAllOption={true}
                onSelectAllToggle={(checked) =>
                  handleSelectAll('status', checked ? filters.unique_status || [] : [])
                }
                openDropdown={openDropdown}
                handleDropdownOpen={handleDropdownOpen}
                handleDropdownClose={handleDropdownClose}
                loading={isFiltersLoading}
              />
            </div>
          )}
        {filters?.unique_resolution_statuses &&
          filters.unique_resolution_statuses?.length > 0 &&
          !shouldHideFilter('resolution_statuses') && (
            <div className="w-56 filter-dropdown-container">
              <FilterDropdown
                label="Resolution status"
                options={filters.unique_resolution_statuses || []}
                selectedOptions={ticketFilter.resolution_statuses || []}
                onOptionToggle={(resolution_status) =>
                  handleFilterChange('resolution_statuses', resolution_status)
                }
                allowMultiple={true}
                selectAllOption={true}
                onSelectAllToggle={(checked) =>
                  handleSelectAll(
                    'resolution_statuses',
                    checked ? filters.unique_resolution_statuses || [] : [],
                  )
                }
                openDropdown={openDropdown}
                handleDropdownOpen={handleDropdownOpen}
                handleDropdownClose={handleDropdownClose}
                loading={isFiltersLoading}
              />
            </div>
          )}
        {filters?.unique_agents &&
          filters.unique_agents?.length > 0 &&
          !shouldHideFilter('agents') && (
            <div className="w-56  filter-dropdown-container">
              <FilterDropdown
                label="Agent name"
                options={filters.unique_agents.map((agent) => ({
                  label: agent.agent_name,
                  value: agent.agent_id,
                }))}
                selectedOptions={selectedAgentIds}
                onOptionToggle={(agentId) => {
                  // Find the full agent object by ID
                  const agentObject = filters.unique_agents.find((a) => a.agent_id === agentId);
                  if (agentObject) {
                    handleFilterChange('agents', agentObject);
                  }
                }}
                allowMultiple={true}
                selectAllOption={true}
                onSelectAllToggle={(checked) =>
                  handleSelectAll('agents', checked ? filters.unique_agents || [] : [])
                }
                openDropdown={openDropdown}
                handleDropdownOpen={handleDropdownOpen}
                handleDropdownClose={handleDropdownClose}
                loading={isFiltersLoading}
              />
            </div>
          )}
        {filters?.unique_experiments &&
          filters.unique_experiments?.length > 0 &&
          !shouldHideFilter('experiment_ids') && (
            <div className="w-56 filter-dropdown-container">
              <FilterDropdown
                label="Experiment"
                options={(filters.unique_experiments as ExperimentOption[]).map((exp) => ({
                  label: exp.experiment_name,
                  value: exp.experiment_id,
                }))}
                selectedOptions={ticketFilter.experiment_ids || []}
                onOptionToggle={(experimentId: string) =>
                  handleFilterChange('experiment_ids', experimentId)
                }
                allowMultiple={true}
                selectAllOption={true}
                onSelectAllToggle={(checked: boolean) => {
                  if (checked) {
                    const allExperimentIds = (filters.unique_experiments as ExperimentOption[]).map(
                      (exp) => exp.experiment_id,
                    );
                    handleSelectAll('experiment_ids', allExperimentIds);
                  } else {
                    handleSelectAll('experiment_ids', []);
                  }
                }}
                openDropdown={openDropdown}
                handleDropdownOpen={handleDropdownOpen}
                handleDropdownClose={handleDropdownClose}
                loading={isFiltersLoading}
              />
            </div>
          )}
        {filters?.unique_versions &&
          filters.unique_versions?.length > 0 &&
          !shouldHideFilter('versions') && (
            <div className="w-56 filter-dropdown-container">
              <FilterDropdown
                label="Version"
                options={(filters.unique_versions || []).map((v) => String(v))}
                selectedOptions={(ticketFilter.versions || []).map((v) => String(v))}
                onOptionToggle={(version) => handleFilterChange('versions', version)}
                allowMultiple={true}
                selectAllOption={true}
                onSelectAllToggle={(checked) =>
                  handleSelectAll(
                    'versions',
                    checked ? (filters.unique_versions || []).map((v) => String(v)) : [],
                  )
                }
                openDropdown={openDropdown}
                handleDropdownOpen={handleDropdownOpen}
                handleDropdownClose={handleDropdownClose}
                loading={isFiltersLoading}
              />
            </div>
          )}
        {filters?.unique_groups &&
          filters.unique_groups?.length > 0 &&
          !shouldHideFilter('groups') && (
            <div className="w-56  filter-dropdown-container">
              <FilterDropdown
                label="Group"
                options={filters.unique_groups || []}
                selectedOptions={ticketFilter.groups || []}
                onOptionToggle={(group) => handleFilterChange('groups', group)}
                allowMultiple={true}
                selectAllOption={true}
                onSelectAllToggle={(checked) =>
                  handleSelectAll('groups', checked ? filters.unique_groups || [] : [])
                }
                openDropdown={openDropdown}
                handleDropdownOpen={handleDropdownOpen}
                handleDropdownClose={handleDropdownClose}
                loading={isFiltersLoading}
              />
            </div>
          )}
        {filters?.unique_reason &&
          filters.unique_reason?.length > 0 &&
          !shouldHideFilter('reasons') && (
            <div className="w-56  filter-dropdown-container">
              <FilterDropdown
                label="Reason"
                options={filters.unique_reason || []}
                selectedOptions={ticketFilter.reasons || []}
                onOptionToggle={(reason) => handleFilterChange('reasons', reason)}
                allowMultiple={true}
                selectAllOption={true}
                onSelectAllToggle={handleSelectAllReasons}
                openDropdown={openDropdown}
                handleDropdownOpen={handleDropdownOpen}
                handleDropdownClose={handleDropdownClose}
                loading={isFiltersLoading}
              />
            </div>
          )}

        {filters?.unique_sentiments &&
          filters.unique_sentiments?.length > 0 &&
          !shouldHideFilter('sentiments') && (
            <div className="w-56  filter-dropdown-container">
              <FilterDropdown
                label="Sentiment"
                options={filters.unique_sentiments || []}
                selectedOptions={ticketFilter.sentiments || []}
                onOptionToggle={(sentiment) => handleFilterChange('sentiments', sentiment)}
                allowMultiple={true}
                selectAllOption={true}
                onSelectAllToggle={(checked) =>
                  handleSelectAll('sentiments', checked ? filters.unique_sentiments || [] : [])
                }
                openDropdown={openDropdown}
                handleDropdownOpen={handleDropdownOpen}
                handleDropdownClose={handleDropdownClose}
                loading={isFiltersLoading}
              />
            </div>
          )}
        {filters?.unique_intents &&
          filters.unique_intents?.length > 0 &&
          !shouldHideFilter('intents') && (
            <div className="w-56 filter-dropdown-container">
              <FilterDropdown
                label="Intents"
                options={filters?.unique_intents || []}
                selectedOptions={ticketFilter.intents || []}
                onOptionToggle={(intents) => handleFilterChange('intents', intents)}
                allowMultiple={true}
                selectAllOption={true}
                onSelectAllToggle={(checked) =>
                  handleSelectAll('intents', checked ? filters?.unique_intents || [] : [])
                }
                openDropdown={openDropdown}
                handleDropdownOpen={handleDropdownOpen}
                handleDropdownClose={handleDropdownClose}
                loading={isFiltersLoading}
              />
            </div>
          )}
        {filters?.unique_sub_intents &&
          filters.unique_sub_intents?.length > 0 &&
          !shouldHideFilter('sub_intents') && (
            <div className="w-56 filter-dropdown-container">
              <FilterDropdown
                label="Sub Intents"
                options={filters?.unique_sub_intents || []}
                selectedOptions={ticketFilter.sub_intents || []}
                onOptionToggle={(sub_intent) => handleFilterChange('sub_intents', sub_intent)}
                allowMultiple={true}
                selectAllOption={true}
                onSelectAllToggle={(checked) =>
                  handleSelectAll('sub_intents', checked ? filters?.unique_sub_intents || [] : [])
                }
                openDropdown={openDropdown}
                handleDropdownOpen={handleDropdownOpen}
                handleDropdownClose={handleDropdownClose}
                loading={isFiltersLoading}
              />
            </div>
          )}
        {filters?.unique_tags && filters.unique_tags?.length > 0 && !shouldHideFilter('tags') && (
          <div className="w-56 filter-dropdown-container">
            <FilterDropdown
              label="Tags"
              options={filters?.unique_tags || []}
              selectedOptions={ticketFilter.tags || []}
              onOptionToggle={(tags) => handleFilterChange('tags', tags)}
              allowMultiple={true}
              selectAllOption={true}
              onSelectAllToggle={(checked) =>
                handleSelectAll('tags', checked ? filters?.unique_tags || [] : [])
              }
              openDropdown={openDropdown}
              handleDropdownOpen={handleDropdownOpen}
              handleDropdownClose={handleDropdownClose}
              loading={isFiltersLoading}
            />
          </div>
        )}
        {filters?.unique_to_numbers &&
          filters.unique_to_numbers?.length > 0 &&
          !shouldHideFilter('to_numbers') && (
            <div className="w-56 filter-dropdown-container">
              <FilterDropdown
                label="Agent phone number"
                options={filters?.unique_to_numbers || []}
                selectedOptions={ticketFilter.to_numbers || []}
                onOptionToggle={(to_number) => handleFilterChange('to_numbers', to_number)}
                allowMultiple={true}
                selectAllOption={true}
                onSelectAllToggle={(checked) =>
                  handleSelectAll('to_numbers', checked ? filters?.unique_to_numbers || [] : [])
                }
                openDropdown={openDropdown}
                handleDropdownOpen={handleDropdownOpen}
                handleDropdownClose={handleDropdownClose}
                loading={isFiltersLoading}
              />
            </div>
          )}
        {filters?.unique_api_names &&
          filters.unique_api_names?.length > 0 &&
          !shouldHideFilter('api_names') && (
            <div className="w-56 filter-dropdown-container">
              <FilterDropdown
                label="APIs"
                options={filters?.unique_api_names || []}
                selectedOptions={ticketFilter.api_names || []}
                onOptionToggle={(api_name) => handleFilterChange('api_names', api_name)}
                allowMultiple={true}
                selectAllOption={true}
                onSelectAllToggle={(checked) =>
                  handleSelectAll('api_names', checked ? filters?.unique_api_names || [] : [])
                }
                openDropdown={openDropdown}
                handleDropdownOpen={handleDropdownOpen}
                handleDropdownClose={handleDropdownClose}
                loading={isFiltersLoading}
              />
            </div>
          )}
        {filters?.unique_api_statuses &&
          filters.unique_api_statuses?.length > 0 &&
          !shouldHideFilter('api_statuses') && (
            <div className="w-56 filter-dropdown-container">
              <FilterDropdown
                label="API statuses"
                options={filters?.unique_api_statuses || []}
                selectedOptions={ticketFilter.api_statuses || []}
                onOptionToggle={(api_status) => handleFilterChange('api_statuses', api_status)}
                allowMultiple={true}
                selectAllOption={true}
                onSelectAllToggle={(checked) =>
                  handleSelectAll('api_statuses', checked ? filters?.unique_api_statuses || [] : [])
                }
                openDropdown={openDropdown}
                handleDropdownOpen={handleDropdownOpen}
                handleDropdownClose={handleDropdownClose}
                loading={isFiltersLoading}
              />
            </div>
          )}
        {filters?.unique_repeat_sessions &&
          filters.unique_repeat_sessions?.length > 0 &&
          !shouldHideFilter('repeat_sessions') && (
            <div className="w-56 filter-dropdown-container">
              <FilterDropdown
                label="Repeat sessions"
                options={filters?.unique_repeat_sessions || []}
                selectedOptions={ticketFilter.repeat_sessions || []}
                onOptionToggle={(repeat_session) =>
                  handleFilterChange('repeat_sessions', repeat_session)
                }
                allowMultiple={true}
                selectAllOption={true}
                onSelectAllToggle={(checked) =>
                  handleSelectAll(
                    'repeat_sessions',
                    checked ? filters?.unique_repeat_sessions || [] : [],
                  )
                }
                openDropdown={openDropdown}
                handleDropdownOpen={handleDropdownOpen}
                handleDropdownClose={handleDropdownClose}
                loading={isFiltersLoading}
              />
            </div>
          )}
        {filters?.unique_sms_success &&
          filters.unique_sms_success?.length > 0 &&
          !shouldHideFilter('sms_success') && (
            <div className="w-56 filter-dropdown-container">
              <FilterDropdown
                label="SMS Success"
                options={filters?.unique_sms_success || []}
                selectedOptions={ticketFilter.sms_success || []}
                onOptionToggle={(sms_success) => handleFilterChange('sms_success', sms_success)}
                allowMultiple={true}
                selectAllOption={true}
                onSelectAllToggle={(checked) =>
                  handleSelectAll('sms_success', checked ? filters?.unique_sms_success || [] : [])
                }
                openDropdown={openDropdown}
                handleDropdownOpen={handleDropdownOpen}
                handleDropdownClose={handleDropdownClose}
                loading={isFiltersLoading}
              />
            </div>
          )}
        {/* Show DWR filters when filters are ready */}
        {filters && !isFiltersLoading && !shouldHideFilter('dwr_results') && (
          <div className="w-56 filter-dropdown-container">
            <FilterDropdown
              label="DWR Result"
              options={[
                { label: 'Resolved', value: DWRResult.YES },
                { label: 'Unresolved', value: DWRResult.NO },
                { label: 'Unclear', value: DWRResult.UNCLEAR },
              ]}
              selectedOptions={ticketFilter.dwr_results || []}
              onOptionToggle={(dwr_result) => handleFilterChange('dwr_results', dwr_result)}
              allowMultiple={true}
              selectAllOption={true}
              onSelectAllToggle={(checked) =>
                handleSelectAll(
                  'dwr_results',
                  checked ? [DWRResult.YES, DWRResult.NO, DWRResult.UNCLEAR] : [],
                )
              }
              openDropdown={openDropdown}
              handleDropdownOpen={handleDropdownOpen}
              handleDropdownClose={handleDropdownClose}
              loading={isFiltersLoading}
            />
          </div>
        )}
        {/* Show DWR collection method filter when filters are ready */}
        {filters && !isFiltersLoading && !shouldHideFilter('dwr_capture_methods') && (
          <div className="w-56 filter-dropdown-container">
            <FilterDropdown
              label="DWR Collection"
              options={[
                { label: 'Voice', value: DWRCaptureMethod.VOICE },
                { label: 'SMS', value: DWRCaptureMethod.SMS },
              ]}
              selectedOptions={ticketFilter.dwr_capture_methods || []}
              onOptionToggle={(capture_method) =>
                handleFilterChange('dwr_capture_methods', capture_method)
              }
              allowMultiple={true}
              selectAllOption={true}
              onSelectAllToggle={(checked) =>
                handleSelectAll(
                  'dwr_capture_methods',
                  checked ? [DWRCaptureMethod.VOICE, DWRCaptureMethod.SMS] : [],
                )
              }
              openDropdown={openDropdown}
              handleDropdownOpen={handleDropdownOpen}
              handleDropdownClose={handleDropdownClose}
              loading={isFiltersLoading}
            />
          </div>
        )}
        {filters && !isFiltersLoading && !shouldHideFilter('has_human_transcript') && (
          <div className="w-56 filter-dropdown-container">
            <FilterDropdown
              label="Human transcript"
              allowMultiple={false}
              options={[
                { label: 'All', value: 'all' },
                { label: 'Has human transcript', value: 'with' },
                {
                  label: 'Does not have human transcript',
                  value: 'without',
                },
              ]}
              selectedOptions={[
                ticketFilter.has_human_transcript === undefined
                  ? 'all'
                  : ticketFilter.has_human_transcript
                    ? 'with'
                    : 'without',
              ]}
              onOptionToggle={(value) => {
                setTicketFilter((prev) => {
                  const next = { ...prev, page: 1 };
                  if (value === 'all') {
                    next.has_human_transcript = undefined;
                  } else if (value === 'with') {
                    next.has_human_transcript = true;
                  } else if (value === 'without') {
                    next.has_human_transcript = false;
                  }
                  return next;
                });
              }}
              selectAllOption={false}
              openDropdown={openDropdown}
              handleDropdownOpen={handleDropdownOpen}
              handleDropdownClose={handleDropdownClose}
              loading={isFiltersLoading}
            />
          </div>
        )}
        {filters &&
          !isFiltersLoading &&
          globalTicketFilter.ticket_medium === TicketMedium.VOICE &&
          !shouldHideFilter('is_outbound') && (
            <div className="w-56 filter-dropdown-container">
              <FilterDropdown
                label="Call direction"
                // Single select: Inbound + Outbound | Outbound | Inbound
                allowMultiple={false}
                options={[
                  { label: 'Inbound + Outbound', value: 'all' },
                  { label: 'Outbound', value: 'outbound' },
                  { label: 'Inbound', value: 'inbound' },
                ]}
                selectedOptions={[
                  (ticketFilter.is_outbound?.length || 0) === 0
                    ? 'all'
                    : ticketFilter.is_outbound?.[0]
                      ? 'outbound'
                      : 'inbound',
                ]}
                onOptionToggle={(value) => {
                  setTicketFilter((prev) => {
                    const next = { ...prev, page: 1 };
                    if (value === 'all') {
                      next.is_outbound = [];
                    } else if (value === 'outbound') {
                      next.is_outbound = [true];
                    } else if (value === 'inbound') {
                      next.is_outbound = [false];
                    }
                    return next;
                  });
                }}
                selectAllOption={false}
                openDropdown={openDropdown}
                handleDropdownOpen={handleDropdownOpen}
                handleDropdownClose={handleDropdownClose}
                loading={isFiltersLoading}
                displayValueFn={(v) =>
                  v === 'all' ? 'Inbound + Outbound' : v.charAt(0).toUpperCase() + v.slice(1)
                }
              />
            </div>
          )}
        {(filters?.unique_languages?.length ?? 0) > 0 && !shouldHideFilter('languages') && (
          <div className="w-56 filter-dropdown-container">
            <FilterDropdown
              label="Languages"
              options={filters?.unique_languages || []}
              selectedOptions={ticketFilter.languages || []}
              onOptionToggle={(language) => {
                handleFilterChange('languages', language);
              }}
              allowMultiple={true}
              selectAllOption={true}
              onSelectAllToggle={(checked) =>
                handleSelectAll('languages', checked ? filters?.unique_languages || [] : [])
              }
              openDropdown={openDropdown}
              handleDropdownOpen={handleDropdownOpen}
              handleDropdownClose={handleDropdownClose}
              loading={isFiltersLoading}
              displayValueFn={(value) => value.charAt(0).toUpperCase() + value.slice(1)}
            />
          </div>
        )}
        {isInGiga &&
          filters?.unique_hallucination_severity &&
          filters.unique_hallucination_severity?.length > 0 &&
          !shouldHideFilter('hallucination_severity') && (
            <div className="w-56 filter-dropdown-container">
              <FilterDropdown
                label="Hallucination Severity"
                options={filters.unique_hallucination_severity || []}
                selectedOptions={ticketFilter.hallucination_severity || []}
                onOptionToggle={(severity) =>
                  handleFilterChange('hallucination_severity', severity)
                }
                allowMultiple={true}
                selectAllOption={true}
                onSelectAllToggle={(checked) =>
                  handleSelectAll(
                    'hallucination_severity',
                    checked ? filters.unique_hallucination_severity || [] : [],
                  )
                }
                openDropdown={openDropdown}
                handleDropdownOpen={handleDropdownOpen}
                handleDropdownClose={handleDropdownClose}
                loading={isFiltersLoading}
              />
            </div>
          )}
        {filters && !isFiltersLoading && !shouldHideFilter('duration_range') && (
          <div className="w-56  filter-dropdown-container">
            <FilterDropdownRange
              label="Duration"
              options={
                ticketFilter.ticket_medium === 'email' ? durationHoursList : durationMinutesList
              }
              selectedMin={ticketFilter.duration_range.min}
              selectedMax={ticketFilter.duration_range.max}
              onOptionSelect={(min, max) => {
                handleFilterChange('duration_range', { min, max });
              }}
              openDropdown={openDropdown}
              handleDropdownOpen={handleDropdownOpen}
              handleDropdownClose={handleDropdownClose}
              loading={isFiltersLoading}
            />
          </div>
        )}
        {/* Custom Fields - pinned to bottom */}
        {(filters?.custom_fields?.length ?? 0) > 0 && customFieldFilterNodes}
      </div>
    </FilterPanel>
  );
};

// Memoized custom fields UI
// Keep below component definition to use hooks safely
const useCustomFieldsUI = (params: {
  filtersCustomFields: Array<{
    id: string;
    name: string;
    field_type: CustomFieldType;
    options?: string[];
  }>;
  ticketFilterCustomFields: Record<string, (boolean | number | string | NumberRange)[]> | undefined;
  openDropdown: string | null;
  handleDropdownOpen: (name: string) => void;
  handleDropdownClose: () => void;
  isFiltersLoading: boolean;
  handleCustomFieldFilterChange: (
    id: string,
    values: (boolean | number | string | NumberRange)[],
  ) => void;
}) => {
  const {
    filtersCustomFields,
    ticketFilterCustomFields,
    openDropdown,
    handleDropdownOpen,
    handleDropdownClose,
    isFiltersLoading,
    handleCustomFieldFilterChange,
  } = params;

  const getCustomFieldValues = useCallback(
    (id: string): (boolean | number | string | NumberRange)[] =>
      (ticketFilterCustomFields ?? {})[id] ?? [],
    [ticketFilterCustomFields],
  );

  const toggleCustomFieldOption = useCallback(
    (id: string, value: string) => {
      const current = getCustomFieldValues(id);
      const exists = current.includes(value);
      const next = exists ? current.filter((v) => v !== value) : [...current, value];
      handleCustomFieldFilterChange(id, next);
    },
    [getCustomFieldValues, handleCustomFieldFilterChange],
  );

  /**
   * Normalizes a value to boolean (handles both boolean and string types)
   */
  const normalizeToBoolean = useCallback((value: unknown): boolean => {
    return typeof value === 'boolean' ? value : String(value).toLowerCase() === 'true';
  }, []);

  /**
   * Toggles a boolean custom field value
   */
  const toggleCustomFieldBoolean = useCallback(
    (id: string, boolValue: boolean) => {
      const current = getCustomFieldValues(id);
      const normalized = current.map(normalizeToBoolean);
      const exists = normalized.includes(boolValue);
      const next = exists
        ? current.filter((v) => normalizeToBoolean(v) !== boolValue)
        : [...current, boolValue];
      handleCustomFieldFilterChange(id, next);
    },
    [getCustomFieldValues, handleCustomFieldFilterChange, normalizeToBoolean],
  );

  const setCustomFieldAll = useCallback(
    (id: string, options: string[], checked: boolean) => {
      handleCustomFieldFilterChange(id, checked ? options : []);
    },
    [handleCustomFieldFilterChange],
  );

  /**
   * Extracts min and max values from a NumberRange object in the values array
   */
  const extractRangeValues = useCallback(
    (values: (boolean | number | string | NumberRange)[]): { minVal: string; maxVal: string } => {
      const range = values.find(
        (v): v is NumberRange =>
          typeof v === 'object' && v !== null && !Array.isArray(v) && ('gte' in v || 'lte' in v),
      );

      return {
        minVal: String(range?.gte ?? ''),
        maxVal: String(range?.lte ?? ''),
      };
    },
    [],
  );

  /**
   * Builds a NumberRange object from min and max values
   */
  const buildRangeFilter = useCallback((minVal: string, maxVal: string): NumberRange | null => {
    const gte = minVal !== '' ? parseFloat(minVal) : undefined;
    const lte = maxVal !== '' ? parseFloat(maxVal) : undefined;

    if (gte === undefined && lte === undefined) return null;

    const result: NumberRange = {};
    if (gte !== undefined && !isNaN(gte)) result.gte = gte;
    if (lte !== undefined && !isNaN(lte)) result.lte = lte;

    return Object.keys(result).length > 0 ? result : null;
  }, []);

  return useMemo(() => {
    if (!filtersCustomFields || filtersCustomFields.length === 0) return null;

    return (
      <>
        <div className="my-2 h-px bg-border" />
        <div className="text-[11px] uppercase tracking-wide text-muted-foreground mb-1 px-1">
          Custom Fields
        </div>
        {filtersCustomFields.map((customField) => {
          if (
            customField.field_type === CustomFieldType.SELECTOR ||
            customField.field_type === CustomFieldType.BOOLEAN
          ) {
            const options =
              customField.field_type === CustomFieldType.BOOLEAN
                ? ['true', 'false']
                : customField.options || [];

            const selectedOptions =
              customField.field_type === CustomFieldType.BOOLEAN
                ? getCustomFieldValues(customField.id)
                    .map((v) => String(v))
                    .filter((v) => v === 'true' || v === 'false')
                : getCustomFieldValues(customField.id)
                    .map((v) => String(v))
                    .filter((v) => Boolean(v));

            return (
              <div key={customField.id} className="w-56 filter-dropdown-container">
                <FilterDropdown
                  label={stringToSentenceCase(customField.name)}
                  options={options}
                  selectedOptions={selectedOptions}
                  onOptionToggle={(value: string) => {
                    if (customField.field_type === CustomFieldType.BOOLEAN) {
                      toggleCustomFieldBoolean(customField.id, value === 'true');
                    } else {
                      toggleCustomFieldOption(customField.id, value);
                    }
                  }}
                  allowMultiple={true}
                  selectAllOption={true}
                  onSelectAllToggle={(checked) => {
                    if (customField.field_type === CustomFieldType.BOOLEAN) {
                      handleCustomFieldFilterChange(customField.id, checked ? [true, false] : []);
                    } else {
                      setCustomFieldAll(customField.id, options as string[], checked);
                    }
                  }}
                  openDropdown={openDropdown}
                  handleDropdownOpen={handleDropdownOpen}
                  handleDropdownClose={handleDropdownClose}
                  loading={isFiltersLoading}
                />
              </div>
            );
          }

          if (customField.field_type === CustomFieldType.STRING) {
            const values = getCustomFieldValues(customField.id) as string[];
            const hasPresenceFilter = values.includes(CustomFieldFilterMode.PRESENCE);
            const textValue = values.find((v) => v !== CustomFieldFilterMode.PRESENCE) || '';
            const dropdownKey = `cf-string-${customField.id}`;

            const displayLabel = hasPresenceFilter
              ? `${stringToSentenceCase(customField.name)}: Present`
              : textValue
                ? `${stringToSentenceCase(customField.name)}: "${textValue.length > 15 ? textValue.slice(0, 15) + '...' : textValue}"`
                : stringToSentenceCase(customField.name);

            return (
              <div key={customField.id} className="w-56 filter-dropdown-container">
                <DropdownMenu
                  modal={false}
                  open={openDropdown === dropdownKey}
                  onOpenChange={(open) =>
                    open ? handleDropdownOpen(dropdownKey) : handleDropdownClose()
                  }
                >
                  <DropdownMenuTrigger asChild>
                    <Button
                      variant="outline"
                      size="sm"
                      className="flex items-center justify-between gap-2 rounded-md h-8 w-full"
                    >
                      <BodySmall className="truncate flex-1 text-left">{displayLabel}</BodySmall>
                    </Button>
                  </DropdownMenuTrigger>
                  <DropdownMenuPrimitive.Portal>
                    <DropdownMenuContent
                      className="w-[280px] p-3 rounded-md"
                      sideOffset={6}
                      align="end"
                      alignOffset={0}
                    >
                      <div className="space-y-3">
                        <div className="flex items-center gap-2 px-1">
                          <Checkbox
                            id={`presence-${customField.id}`}
                            checked={hasPresenceFilter}
                            onCheckedChange={(checked) => {
                              handleCustomFieldFilterChange(
                                customField.id,
                                checked
                                  ? [CustomFieldFilterMode.PRESENCE]
                                  : textValue
                                    ? [textValue]
                                    : [],
                              );
                            }}
                          />
                          <label
                            htmlFor={`presence-${customField.id}`}
                            className="text-sm cursor-pointer select-none"
                          >
                            <BodySmall>Show tickets with this custom field</BodySmall>
                          </label>
                        </div>
                        {!hasPresenceFilter && (
                          <div className="space-y-1">
                            <BodySmall className="px-1">Contains</BodySmall>
                            <Input
                              autoFocus
                              type="text"
                              placeholder="Type to filter..."
                              value={textValue}
                              onChange={(e) =>
                                handleCustomFieldFilterChange(
                                  customField.id,
                                  e.target.value ? [e.target.value] : [],
                                )
                              }
                              className="h-9"
                            />
                          </div>
                        )}
                      </div>
                    </DropdownMenuContent>
                  </DropdownMenuPrimitive.Portal>
                </DropdownMenu>
              </div>
            );
          }

          if (customField.field_type === CustomFieldType.NUMBER) {
            const values = getCustomFieldValues(customField.id) as (
              | boolean
              | number
              | string
              | NumberRange
            )[];
            const hasPresenceFilter = values.some((v) => v === CustomFieldFilterMode.PRESENCE);
            const { minVal, maxVal } = extractRangeValues(values);
            const dropdownKey = `cf-number-${customField.id}`;

            const displayLabel = hasPresenceFilter
              ? `${stringToSentenceCase(customField.name)}: Present`
              : minVal || maxVal
                ? `${stringToSentenceCase(customField.name)}: ${minVal || '-'} - ${maxVal || '∞'}`
                : stringToSentenceCase(customField.name);

            const handlePresenceToggle = (checked: boolean) => {
              if (checked) {
                handleCustomFieldFilterChange(customField.id, [CustomFieldFilterMode.PRESENCE]);
              } else {
                const range = buildRangeFilter(minVal, maxVal);
                handleCustomFieldFilterChange(customField.id, range ? [range] : []);
              }
            };

            const handleMinChange = (newMinVal: string) => {
              const range = buildRangeFilter(newMinVal, maxVal);
              handleCustomFieldFilterChange(customField.id, range ? [range] : []);
            };

            const handleMaxChange = (newMaxVal: string) => {
              const range = buildRangeFilter(minVal, newMaxVal);
              handleCustomFieldFilterChange(customField.id, range ? [range] : []);
            };

            return (
              <div key={customField.id} className="w-56 filter-dropdown-container">
                <DropdownMenu
                  modal={false}
                  open={openDropdown === dropdownKey}
                  onOpenChange={(open) =>
                    open ? handleDropdownOpen(dropdownKey) : handleDropdownClose()
                  }
                >
                  <DropdownMenuTrigger asChild>
                    <Button
                      variant="outline"
                      size="sm"
                      className="flex items-center justify-between gap-2 rounded-md h-8 w-full"
                    >
                      <BodySmall className="truncate flex-1 text-left">{displayLabel}</BodySmall>
                    </Button>
                  </DropdownMenuTrigger>
                  <DropdownMenuPrimitive.Portal>
                    <DropdownMenuContent
                      className="w-[280px] p-3 rounded-md"
                      sideOffset={6}
                      align="end"
                      alignOffset={0}
                    >
                      <div className="space-y-3">
                        <div className="flex items-center gap-2 px-1">
                          <Checkbox
                            id={`presence-${customField.id}`}
                            checked={hasPresenceFilter}
                            onCheckedChange={handlePresenceToggle}
                          />
                          <label
                            htmlFor={`presence-${customField.id}`}
                            className="text-sm cursor-pointer select-none"
                          >
                            <BodySmall>Show tickets with this custom field</BodySmall>
                          </label>
                        </div>
                        {!hasPresenceFilter && (
                          <>
                            <div className="space-y-1">
                              <BodySmall className="px-1">Minimum</BodySmall>
                              <Input
                                type="number"
                                placeholder="Min"
                                value={minVal}
                                onChange={(e) => handleMinChange(e.target.value)}
                                className="h-9"
                              />
                            </div>
                            <div className="space-y-1">
                              <BodySmall className="px-1">Maximum</BodySmall>
                              <Input
                                type="number"
                                placeholder="Max"
                                value={maxVal}
                                onChange={(e) => handleMaxChange(e.target.value)}
                                className="h-9"
                              />
                            </div>
                          </>
                        )}
                      </div>
                    </DropdownMenuContent>
                  </DropdownMenuPrimitive.Portal>
                </DropdownMenu>
              </div>
            );
          }

          // JSON/OBJECT - only support "Present" filter
          if (customField.field_type === CustomFieldType.OBJECT) {
            const values = getCustomFieldValues(customField.id) as string[];
            const hasPresenceFilter = values.includes(CustomFieldFilterMode.PRESENCE);
            const dropdownKey = `cf-object-${customField.id}`;

            return (
              <div key={customField.id} className="w-56 filter-dropdown-container">
                <DropdownMenu
                  modal={false}
                  open={openDropdown === dropdownKey}
                  onOpenChange={(open) =>
                    open ? handleDropdownOpen(dropdownKey) : handleDropdownClose()
                  }
                >
                  <DropdownMenuTrigger asChild>
                    <Button
                      variant="outline"
                      size="sm"
                      className="flex items-center justify-between gap-2 rounded-md h-8 w-full"
                    >
                      <BodySmall className="truncate flex-1 text-left">
                        {hasPresenceFilter
                          ? `${stringToSentenceCase(customField.name)}: Present`
                          : stringToSentenceCase(customField.name)}
                      </BodySmall>
                    </Button>
                  </DropdownMenuTrigger>
                  <DropdownMenuPrimitive.Portal>
                    <DropdownMenuContent
                      className="w-[280px] p-3 rounded-md"
                      sideOffset={6}
                      align="end"
                      alignOffset={0}
                    >
                      <div className="space-y-2">
                        <div className="flex items-center gap-2 px-1">
                          <Checkbox
                            id={`presence-${customField.id}`}
                            checked={hasPresenceFilter}
                            onCheckedChange={(checked) => {
                              handleCustomFieldFilterChange(
                                customField.id,
                                checked ? [CustomFieldFilterMode.PRESENCE] : [],
                              );
                            }}
                          />
                          <label
                            htmlFor={`presence-${customField.id}`}
                            className="text-sm cursor-pointer select-none"
                          >
                            <BodySmall>Show tickets with this custom field</BodySmall>
                          </label>
                        </div>
                        <div className="px-1">
                          <BodySmall className="text-muted-foreground text-xs">
                            JSON fields only support presence filtering
                          </BodySmall>
                        </div>
                      </div>
                    </DropdownMenuContent>
                  </DropdownMenuPrimitive.Portal>
                </DropdownMenu>
              </div>
            );
          }

          return null;
        })}
      </>
    );
  }, [
    filtersCustomFields,
    getCustomFieldValues,
    handleCustomFieldFilterChange,
    handleDropdownClose,
    handleDropdownOpen,
    isFiltersLoading,
    openDropdown,
    setCustomFieldAll,
    toggleCustomFieldOption,
    toggleCustomFieldBoolean,
  ]);
};

// Hook wrapper for cleaner usage in component
const useCustomFieldsMemo = (
  filters:
    | {
        custom_fields?: Array<{
          id: string;
          name: string;
          field_type: CustomFieldType;
          options?: string[];
        }>;
      }
    | undefined,
  ticketFilter: { custom_fields?: Record<string, (boolean | number | string | NumberRange)[]> },
  openDropdown: string | null,
  handleDropdownOpen: (name: string) => void,
  handleDropdownClose: () => void,
  isFiltersLoading: boolean,
  handleCustomFieldFilterChange: (
    id: string,
    values: (boolean | number | string | NumberRange)[],
  ) => void,
) => {
  return useCustomFieldsUI({
    filtersCustomFields: filters?.custom_fields ?? [],
    ticketFilterCustomFields: ticketFilter.custom_fields,
    openDropdown,
    handleDropdownOpen,
    handleDropdownClose,
    isFiltersLoading,
    handleCustomFieldFilterChange,
  });
};
