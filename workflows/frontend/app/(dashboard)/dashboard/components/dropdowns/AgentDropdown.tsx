import React from 'react';
import FilterDropdown from '@/components/ui/FilterDropdown';
import { orgConfigsAtom } from '@/jotai/auth';
import { useAtomValue } from 'jotai';
import { GlobalTicketFilter } from '../../types';
import { AgentType } from '@/app/(dashboard)/agents/types';

interface AgentDropdownProps {
  globalTicketFilter: GlobalTicketFilter;
  setGlobalTicketFilter: (updater: (prev: GlobalTicketFilter) => GlobalTicketFilter) => void;
  openDropdown: string | null;
  handleDropdownOpen: (dropdownName: string) => void;
  handleDropdownClose: () => void;
  isLoading: boolean;
  setIsEditMode: (mode: boolean) => void;
}

export const AgentDropdown: React.FC<AgentDropdownProps> = ({
  globalTicketFilter,
  setGlobalTicketFilter,
  openDropdown,
  handleDropdownOpen,
  handleDropdownClose,
  isLoading,
  setIsEditMode,
}) => {
  const orgConfigs = useAtomValue(orgConfigsAtom);

  // Filter agents by ticket_medium using agent_type from backend
  const availableAgents = React.useMemo(() => {
    const ticketMedium = globalTicketFilter.ticket_medium;
    return (orgConfigs?.agent_versions || []).filter((agent) => {
      return (
        agent.agent_type === ticketMedium?.toLowerCase() ||
        agent.agent_type === AgentType.MULTI_MODAL.toLowerCase()
      );
    });
  }, [orgConfigs?.agent_versions, globalTicketFilter.ticket_medium]);

  // Always reset agent selection when agents change, component mounts, or ticket medium changes
  React.useEffect(() => {
    if (availableAgents.length === 1) {
      // Auto-select if there's only one agent
      setGlobalTicketFilter((prev) => ({
        ...prev,
        selected_agent_template_id: availableAgents[0].agent_template_id,
        agent_versions: [], // Clear versions when agent changes
        experiment_ids: [], // Clear experiments when agent changes
      }));
    } else {
      // Reset selection if there are multiple agents or no agents
      setGlobalTicketFilter((prev) => ({
        ...prev,
        selected_agent_template_id: undefined,
        agent_versions: [], // Clear versions when agent changes
        experiment_ids: [], // Clear experiments when agent changes
      }));
    }
  }, [availableAgents, globalTicketFilter.ticket_medium, setGlobalTicketFilter]);

  // Clear agent selection when component unmounts
  React.useEffect(() => {
    return () => {
      setGlobalTicketFilter((prev) => ({
        ...prev,
        selected_agent_template_id: undefined,
        agent_versions: [],
        experiment_ids: [],
      }));
    };
  }, [setGlobalTicketFilter]);

  return (
    <>
      {/* Agent Template Dropdown - only show if more than 1 agent */}
      {availableAgents.length > 1 && (
        <FilterDropdown
          label="Agent"
          triggerClassName="w-auto px-3"
          disableTruncation={true}
          options={availableAgents.map((agent) => ({
            label: agent.agent_name,
            value: agent.agent_template_id,
          }))}
          selectedOptions={
            globalTicketFilter.selected_agent_template_id
              ? [globalTicketFilter.selected_agent_template_id]
              : []
          }
          onOptionToggle={(agentTemplateId: string) => {
            setIsEditMode(false);
            setGlobalTicketFilter((prev) => ({
              ...prev,
              selected_agent_template_id:
                prev.selected_agent_template_id === agentTemplateId ? undefined : agentTemplateId,
              agent_versions: [], // Clear versions when agent template changes
              experiment_ids: [], // Clear experiments when agent template changes
            }));
          }}
          allowMultiple={false}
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
