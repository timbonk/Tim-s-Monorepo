'use client';

import FilterDropdown from '@/components/ui/FilterDropdown';
import { FilterPanel } from '@/components/ui/filter-panel';
import { QATicketFilters, QAStatus, QAPriority } from '../types';
import { useAtom } from 'jotai';
import { useState } from 'react';
import { qaTicketFilterAtom } from '@/jotai/qa';

interface QAFilterPanelProps {
  qaAttributes: {
    reviewers: Array<{ user_id: string; user_name: string }>;
    agents: Array<{ agent_template_id: string; agent_name: string }>;
    statuses: QAStatus[];
    priorities: QAPriority[];
  } | null;
  isLoading: boolean;
}

export const QAFilterPanel = ({ qaAttributes, isLoading }: QAFilterPanelProps) => {
  const [qaTicketFilter, setQATicketFilter] = useAtom(qaTicketFilterAtom);

  const [openDropdown, setOpenDropdown] = useState<string | null>(null);

  const handleDropdownOpen = (dropdownId: string) => {
    setOpenDropdown(dropdownId);
  };

  const handleDropdownClose = () => {
    setOpenDropdown(null);
  };

  const handleFilterToggle = (key: keyof QATicketFilters, value: any) => {
    setQATicketFilter((prev: QATicketFilters) => {
      const currentValue = prev[key];
      // If the same value is selected, clear it (toggle off)
      if (currentValue === value) {
        return {
          ...prev,
          [key]: undefined,
          page: 1,
        };
      }
      // Otherwise, set the new value
      return {
        ...prev,
        [key]: value,
        page: 1,
      };
    });
  };

  // Calculate active filter count
  const activeFilterCount = [
    ...(qaTicketFilter.reviewer_id ? [1] : []),
    ...(qaTicketFilter.status ? [1] : []),
    ...(qaTicketFilter.priority ? [1] : []),
  ].length;

  return (
    <FilterPanel activeFilterCount={activeFilterCount}>
      <div className="grid w-full gap-2">
        <style jsx global>{`
          .filter-dropdown-container > div,
          .filter-dropdown-container button {
            width: 100%;
          }
        `}</style>

        {/* Reviewer Filter */}
        {qaAttributes?.reviewers && qaAttributes.reviewers.length > 0 && (
          <div className="w-56 filter-dropdown-container">
            <FilterDropdown
              label="Reviewer"
              options={qaAttributes.reviewers.map((reviewer) => ({
                label: reviewer.user_name,
                value: reviewer.user_id,
              }))}
              selectedOptions={
                qaTicketFilter.reviewer_id
                  ? Array.isArray(qaTicketFilter.reviewer_id)
                    ? qaTicketFilter.reviewer_id
                    : [qaTicketFilter.reviewer_id]
                  : []
              }
              onOptionToggle={(reviewerId) => handleFilterToggle('reviewer_id', reviewerId)}
              allowMultiple={false}
              selectAllOption={false}
              openDropdown={openDropdown}
              handleDropdownOpen={handleDropdownOpen}
              handleDropdownClose={handleDropdownClose}
              loading={isLoading}
            />
          </div>
        )}

        {/* Status Filter */}
        {qaAttributes?.statuses && qaAttributes.statuses.length > 0 && (
          <div className="w-56 filter-dropdown-container">
            <FilterDropdown
              label="Status"
              options={qaAttributes.statuses.map((status) => ({
                label: status,
                value: status,
              }))}
              selectedOptions={
                qaTicketFilter.status
                  ? Array.isArray(qaTicketFilter.status)
                    ? qaTicketFilter.status
                    : [qaTicketFilter.status]
                  : []
              }
              onOptionToggle={(status) => handleFilterToggle('status', status)}
              allowMultiple={false}
              selectAllOption={false}
              openDropdown={openDropdown}
              handleDropdownOpen={handleDropdownOpen}
              handleDropdownClose={handleDropdownClose}
              loading={isLoading}
            />
          </div>
        )}

        {/* Priority Filter */}
        {qaAttributes?.priorities && qaAttributes.priorities.length > 0 && (
          <div className="w-56 filter-dropdown-container">
            <FilterDropdown
              label="Priority"
              options={qaAttributes.priorities.map((priority) => ({
                label: priority,
                value: priority,
              }))}
              selectedOptions={
                qaTicketFilter.priority
                  ? Array.isArray(qaTicketFilter.priority)
                    ? qaTicketFilter.priority
                    : [qaTicketFilter.priority]
                  : []
              }
              onOptionToggle={(priority) => handleFilterToggle('priority', priority)}
              allowMultiple={false}
              selectAllOption={false}
              openDropdown={openDropdown}
              handleDropdownOpen={handleDropdownOpen}
              handleDropdownClose={handleDropdownClose}
              loading={isLoading}
            />
          </div>
        )}
      </div>
    </FilterPanel>
  );
};
