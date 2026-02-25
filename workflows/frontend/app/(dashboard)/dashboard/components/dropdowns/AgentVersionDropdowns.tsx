import React from 'react';
import FilterDropdown from '@/components/ui/FilterDropdown';
import { orgConfigsAtom } from '@/jotai/auth';
import { useAtomValue } from 'jotai';
import { GlobalTicketFilter } from '../../types';
import { AgentType } from '@/app/(dashboard)/agents/types';

interface AgentVersionDropdownsProps {
  globalTicketFilter: GlobalTicketFilter;
  setGlobalTicketFilter: (updater: (prev: GlobalTicketFilter) => GlobalTicketFilter) => void;
  openDropdown: string | null;
  handleDropdownOpen: (dropdownName: string) => void;
  handleDropdownClose: () => void;
  isLoading: boolean;
  setIsEditMode: (mode: boolean) => void;
}

export const AgentVersionDropdowns: React.FC<AgentVersionDropdownsProps> = ({
  globalTicketFilter,
  setGlobalTicketFilter,
  openDropdown,
  handleDropdownOpen,
  handleDropdownClose,
  isLoading,
  setIsEditMode,
}) => {
  const orgConfigs = useAtomValue(orgConfigsAtom);

  // Filter agents by current ticket medium (including MULTI_MODAL)
  const availableAgents = React.useMemo(
    () =>
      (orgConfigs?.agent_versions || []).filter(
        (agent) =>
          agent.agent_type === globalTicketFilter.ticket_medium?.toLowerCase() ||
          agent.agent_type === AgentType.MULTI_MODAL.toLowerCase(),
      ),
    [orgConfigs?.agent_versions, globalTicketFilter.ticket_medium],
  );

  // Determine if agent is selected (either by dropdown or auto-selected)
  const isAgentSelected =
    globalTicketFilter.selected_agent_template_id || availableAgents.length === 1;

  // Determine if we should show agent version dropdown
  // Show if agent is selected AND no experiments are selected
  const shouldShowAgentVersionDropdown =
    isAgentSelected &&
    (!globalTicketFilter.experiment_ids || globalTicketFilter.experiment_ids.length === 0);

  return (
    <>
      {/* Agent Versions Dropdown - only show when agent is selected AND no experiments are selected */}
      {shouldShowAgentVersionDropdown && (
        <FilterDropdown
          triggerClassName="w-auto px-3"
          labelClassName="w-auto"
          disableTruncation={true}
          label="Recent Versions"
          options={(() => {
            const selectedAgent = availableAgents.find(
              (agent) =>
                agent.agent_template_id === globalTicketFilter.selected_agent_template_id ||
                (availableAgents.length === 1 &&
                  agent.agent_template_id === availableAgents[0].agent_template_id),
            );

            if (!selectedAgent) return [];

            return selectedAgent.agent_versions.map((version) => ({
              label: `${version.is_draft ? 'Draft' : `Version ${version.version}`}${version.is_live ? ' (Live)' : ''}`,
              value: version.is_draft ? 'null' : String(version.version),
            }));
          })()}
          selectedOptions={(globalTicketFilter.agent_versions || []).map((v) =>
            v === null ? 'null' : v.toString(),
          )}
          onOptionToggle={(agentVersionKey: string) => {
            setIsEditMode(false);
            const parsedValue = agentVersionKey === 'null' ? null : parseInt(agentVersionKey, 10);
            setGlobalTicketFilter((prev) => {
              const isCurrentlySelected = prev.agent_versions?.some(
                (v) => (v === null ? 'null' : v.toString()) === agentVersionKey,
              );

              if (isCurrentlySelected) {
                // Deselecting - always allow
                return {
                  ...prev,
                  agent_versions:
                    prev.agent_versions?.filter(
                      (v) => (v === null ? 'null' : v.toString()) !== agentVersionKey,
                    ) || [],
                };
              } else {
                // Selecting
                return {
                  ...prev,
                  agent_versions: [...(prev.agent_versions || []), parsedValue],
                };
              }
            });
          }}
          isOptionDisabled={(agentVersionKey: string) => {
            // Disable if already have 2 selected and this option is not selected
            const isCurrentlySelected = globalTicketFilter.agent_versions?.some(
              (v) => (v === null ? 'null' : v.toString()) === agentVersionKey,
            );
            return !isCurrentlySelected && (globalTicketFilter.agent_versions || []).length >= 2;
          }}
          maxSelectionsMessage="Only 2 versions can be selected at a time"
          allowMultiple={true}
          openDropdown={openDropdown}
          handleDropdownOpen={handleDropdownOpen}
          handleDropdownClose={handleDropdownClose}
          loading={isLoading}
          showSelectedValue={true}
          showSearch={true}
        />
      )}
    </>
  );
};
