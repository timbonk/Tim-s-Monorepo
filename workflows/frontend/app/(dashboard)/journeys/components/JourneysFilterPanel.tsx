'use client';

import FilterDropdown from '@/components/ui/FilterDropdown';
import { resetJourneysFilterAtom, journeysTicketFilterAtom } from '@/jotai/journeys';
import { useAtom, useAtomValue, useSetAtom } from 'jotai';
import { useFilters } from '../../tickets/page.state';
import FilterDropdownRange from '@/components/ui/FilterDropdownRange';
import { durationHoursList } from '@/app/lists/duration_hours_list';
import { durationMinutesList } from '@/app/lists/duration_minutes_list';
import { FilterPanel } from '@/components/ui/filter-panel';
import React from 'react';
import useIsUserInGiga from '@/hooks/auth/useIsGigaEmployee';
import { globalTicketFilterAtom } from '@/jotai/dashboard';
import { getLanguageNameFromCode, getLanguageCodePrefix } from '@/lib/language/languageMap';

export const JourneysFilterPanel = () => {
  const [journeyFilter, setJourneyFilter] = useAtom(journeysTicketFilterAtom);
  const globalTicketFilter = useAtomValue(globalTicketFilterAtom);
  const resetJourneyFilter = useSetAtom(resetJourneysFilterAtom);
  const isInGiga = useIsUserInGiga();

  const { data: filters, isLoading: isFiltersLoading } = useFilters();

  // Calculate the number of active filters
  const activeFilterCount = [
    ...((journeyFilter.intents?.length || 0) > 0 ? [1] : []),
    ...((journeyFilter.sub_intents?.length || 0) > 0 ? [1] : []),
    ...((journeyFilter.tags?.length || 0) > 0 ? [1] : []),
    ...((journeyFilter.resolution_statuses?.length || 0) > 0 ? [1] : []),
    ...((journeyFilter.agents?.length || 0) > 0 ? [1] : []),
    ...((journeyFilter.groups?.length || 0) > 0 ? [1] : []),
    ...((journeyFilter.reasons?.length || 0) > 0 ? [1] : []),
    ...((journeyFilter.sentiments?.length || 0) > 0 ? [1] : []),

    ...((journeyFilter.ticket_types?.length || 0) > 0 ? [1] : []),
    ...((journeyFilter.to_numbers?.length || 0) > 0 ? [1] : []),
    ...((journeyFilter.api_names?.length || 0) > 0 ? [1] : []),
    ...((journeyFilter.api_statuses?.length || 0) > 0 ? [1] : []),
    ...((journeyFilter.repeat_sessions?.length || 0) > 0 ? [1] : []),
    ...((journeyFilter.sms_success?.length || 0) > 0 ? [1] : []),
    ...((journeyFilter.hallucination_severity?.length || 0) > 0 ? [1] : []),
    ...((journeyFilter.languages?.length || 0) > 0 ? [1] : []),
    ...(journeyFilter.duration_range?.min !== 0 && journeyFilter.duration_range?.max !== 0
      ? [1]
      : []),
  ].length;

  const handleFilterChange = (key: string, value: any) => {
    setJourneyFilter((prev) => {
      const updatedFilters = { ...prev };
      updatedFilters.page = 1;

      // Handle different filter types
      if (key === 'duration_range') {
        updatedFilters.duration_range = value as { min: number; max: number };
      } else if (key === 'agents') {
        // Special handling for agents
        const agentValue = value as any;

        // Initialize agents array if undefined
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
            updatedFilters.agents = [...updatedFilters.agents, agentValue];
          }
        }
      } else {
        // Generic handler for all array-based filters
        const filterKey = key as keyof typeof updatedFilters;
        const filterValue = value as string;

        // Initialize array if undefined
        if (!updatedFilters[filterKey]) {
          (updatedFilters[filterKey] as any) = [];
        }

        const currentArray = updatedFilters[filterKey] as string[];

        if (currentArray.includes(filterValue)) {
          // Remove if already exists
          (updatedFilters[filterKey] as any) = currentArray.filter((item) => item !== filterValue);
        } else {
          // Add if doesn't exist
          (updatedFilters[filterKey] as any) = [...currentArray, filterValue];
        }
      }

      return updatedFilters;
    });
  };

  const handleSelectAll = (key: string, values: any[]) => {
    setJourneyFilter((prev) => ({
      ...prev,
      [key]: values,
    }));
  };

  // Get selected agent IDs for the dropdown
  const selectedAgentIds = React.useMemo(() => {
    if (!journeyFilter.agents || !Array.isArray(journeyFilter.agents)) {
      return [];
    }
    return journeyFilter.agents
      .filter((agent) => agent && agent.agent_id)
      .map((agent) => agent.agent_id);
  }, [journeyFilter.agents]);

  // Mock dropdown state (you can implement proper state management if needed)
  const [openDropdown, setOpenDropdown] = React.useState<string | null>(null);

  const handleDropdownOpen = (dropdownId: string) => {
    setOpenDropdown(dropdownId);
  };

  const handleDropdownClose = () => {
    setOpenDropdown(null);
  };

  return (
    <FilterPanel activeFilterCount={activeFilterCount} resetTicketFilter={resetJourneyFilter}>
      <div className="grid w-full gap-2">
        <style jsx global>{`
          .filter-dropdown-container > div,
          .filter-dropdown-container button {
            width: 100%;
          }
        `}</style>

        {filters?.unique_status && filters.unique_status?.length > 0 && (
          <div className="w-56 filter-dropdown-container">
            <FilterDropdown
              label="Status"
              options={filters.unique_status || []}
              selectedOptions={journeyFilter.statuses || []}
              onOptionToggle={(status) => handleFilterChange('statuses', status)}
              allowMultiple={true}
              selectAllOption={true}
              onSelectAllToggle={(checked) =>
                handleSelectAll('statuses', checked ? filters.unique_status || [] : [])
              }
              openDropdown={openDropdown}
              handleDropdownOpen={handleDropdownOpen}
              handleDropdownClose={handleDropdownClose}
              loading={isFiltersLoading}
            />
          </div>
        )}

        {filters?.unique_intents && filters.unique_intents?.length > 0 && (
          <div className="w-56 filter-dropdown-container">
            <FilterDropdown
              label="Intents"
              options={filters?.unique_intents || []}
              selectedOptions={journeyFilter.intents || []}
              onOptionToggle={(intent) => handleFilterChange('intents', intent)}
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

        {filters?.unique_sub_intents && filters.unique_sub_intents?.length > 0 && (
          <div className="w-56 filter-dropdown-container">
            <FilterDropdown
              label="Sub Intents"
              options={filters?.unique_sub_intents || []}
              selectedOptions={journeyFilter.sub_intents || []}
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

        {filters?.unique_tags && filters.unique_tags?.length > 0 && (
          <div className="w-56 filter-dropdown-container">
            <FilterDropdown
              label="Tags"
              options={filters?.unique_tags || []}
              selectedOptions={journeyFilter.tags || []}
              onOptionToggle={(tag) => handleFilterChange('tags', tag)}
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

        {filters?.unique_resolution_statuses && filters.unique_resolution_statuses?.length > 0 && (
          <div className="w-56 filter-dropdown-container">
            <FilterDropdown
              label="Resolution Status"
              options={filters.unique_resolution_statuses || []}
              selectedOptions={journeyFilter.resolution_statuses || []}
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

        {filters?.unique_agents && filters.unique_agents?.length > 0 && (
          <div className="w-56 filter-dropdown-container">
            <FilterDropdown
              label="Agent Name"
              options={filters.unique_agents.map((agent) => ({
                label: agent.agent_name,
                value: agent.agent_id,
              }))}
              selectedOptions={selectedAgentIds}
              onOptionToggle={(agentId) => {
                const agentObject = filters.unique_agents.find((a) => a.agent_id === agentId);
                if (agentObject) {
                  handleFilterChange('agents', agentObject);
                }
              }}
              allowMultiple={true}
              selectAllOption={true}
              onSelectAllToggle={(checked) => {
                if (checked) {
                  handleSelectAll('agents', filters.unique_agents || []);
                } else {
                  handleSelectAll('agents', []);
                }
              }}
              openDropdown={openDropdown}
              handleDropdownOpen={handleDropdownOpen}
              handleDropdownClose={handleDropdownClose}
              loading={isFiltersLoading}
            />
          </div>
        )}

        {filters?.unique_groups && filters.unique_groups?.length > 0 && (
          <div className="w-56 filter-dropdown-container">
            <FilterDropdown
              label="Group"
              options={filters.unique_groups || []}
              selectedOptions={journeyFilter.groups || []}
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

        {filters?.unique_reason && filters.unique_reason?.length > 0 && (
          <div className="w-56 filter-dropdown-container">
            <FilterDropdown
              label="Reason"
              options={filters.unique_reason || []}
              selectedOptions={journeyFilter.reasons || []}
              onOptionToggle={(reason) => handleFilterChange('reasons', reason)}
              allowMultiple={true}
              selectAllOption={true}
              onSelectAllToggle={(checked) =>
                handleSelectAll('reasons', checked ? filters.unique_reason || [] : [])
              }
              openDropdown={openDropdown}
              handleDropdownOpen={handleDropdownOpen}
              handleDropdownClose={handleDropdownClose}
              loading={isFiltersLoading}
            />
          </div>
        )}

        {filters?.unique_sentiments && filters.unique_sentiments?.length > 0 && (
          <div className="w-56 filter-dropdown-container">
            <FilterDropdown
              label="Sentiment"
              options={filters.unique_sentiments || []}
              selectedOptions={journeyFilter.sentiments || []}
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

        {/* signals filter removed */}

        {filters?.unique_ticket_type && filters.unique_ticket_type?.length > 0 && (
          <div className="w-56 filter-dropdown-container">
            <FilterDropdown
              label="Ticket Types"
              options={filters?.unique_ticket_type || []}
              selectedOptions={journeyFilter.ticket_types || []}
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

        {filters?.unique_to_numbers && filters.unique_to_numbers?.length > 0 && (
          <div className="w-56 filter-dropdown-container">
            <FilterDropdown
              label="Agent Phone Number"
              options={filters?.unique_to_numbers || []}
              selectedOptions={journeyFilter.to_numbers || []}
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

        {filters?.unique_api_names && filters.unique_api_names?.length > 0 && (
          <div className="w-56 filter-dropdown-container">
            <FilterDropdown
              label="APIs"
              options={filters?.unique_api_names || []}
              selectedOptions={journeyFilter.api_names || []}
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

        {filters?.unique_api_statuses && filters.unique_api_statuses?.length > 0 && (
          <div className="w-56 filter-dropdown-container">
            <FilterDropdown
              label="API Statuses"
              options={filters?.unique_api_statuses || []}
              selectedOptions={journeyFilter.api_statuses || []}
              onOptionToggle={(api_status) => handleFilterChange('api_statuses', api_status)}
              allowMultiple={true}
              selectAllOption={true}
              onSelectAllToggle={(checked) =>
                handleSelectAll('api_statuses', checked ? filters.unique_api_statuses || [] : [])
              }
              openDropdown={openDropdown}
              handleDropdownOpen={handleDropdownOpen}
              handleDropdownClose={handleDropdownClose}
              loading={isFiltersLoading}
            />
          </div>
        )}

        {filters?.unique_repeat_sessions && filters.unique_repeat_sessions?.length > 0 && (
          <div className="w-56 filter-dropdown-container">
            <FilterDropdown
              label="Repeat Sessions"
              options={filters?.unique_repeat_sessions || []}
              selectedOptions={journeyFilter.repeat_sessions || []}
              onOptionToggle={(repeat_session) =>
                handleFilterChange('repeat_sessions', repeat_session)
              }
              allowMultiple={true}
              selectAllOption={true}
              onSelectAllToggle={(checked) =>
                handleSelectAll(
                  'repeat_sessions',
                  checked ? filters.unique_repeat_sessions || [] : [],
                )
              }
              openDropdown={openDropdown}
              handleDropdownOpen={handleDropdownOpen}
              handleDropdownClose={handleDropdownClose}
              loading={isFiltersLoading}
            />
          </div>
        )}

        {filters?.unique_sms_success && filters.unique_sms_success?.length > 0 && (
          <div className="w-56 filter-dropdown-container">
            <FilterDropdown
              label="SMS Success"
              options={filters?.unique_sms_success || []}
              selectedOptions={journeyFilter.sms_success || []}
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

        {(filters?.unique_languages?.length ?? 0) > 0 && (
          <div className="w-56 filter-dropdown-container">
            <FilterDropdown
              label="Languages"
              options={filters?.unique_languages || []}
              selectedOptions={journeyFilter.languages || []}
              onOptionToggle={(language) => {
                handleFilterChange('languages', language);
              }}
              allowMultiple={true}
              selectAllOption={true}
              onSelectAllToggle={(checked) => {
                if (checked) {
                  handleSelectAll('languages', filters?.unique_languages || []);
                } else {
                  handleSelectAll('languages', []);
                }
              }}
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
          filters.unique_hallucination_severity?.length > 0 && (
            <div className="w-56 filter-dropdown-container">
              <FilterDropdown
                label="Hallucination Severity"
                options={filters.unique_hallucination_severity || []}
                selectedOptions={journeyFilter.hallucination_severity || []}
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

        <div className="w-56 filter-dropdown-container">
          <FilterDropdownRange
            label="Duration"
            options={
              globalTicketFilter.ticket_medium === 'email' ? durationHoursList : durationMinutesList
            }
            selectedMin={journeyFilter.duration_range?.min || 0}
            selectedMax={journeyFilter.duration_range?.max || 0}
            onOptionSelect={(min, max) => {
              handleFilterChange('duration_range', { min, max });
            }}
            openDropdown={openDropdown}
            handleDropdownOpen={handleDropdownOpen}
            handleDropdownClose={handleDropdownClose}
            loading={isFiltersLoading}
          />
        </div>
      </div>
    </FilterPanel>
  );
};
