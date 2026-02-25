import React from 'react';
import FilterDropdown from '@/components/ui/FilterDropdown';
import { orgConfigsAtom } from '@/jotai/auth';
import { OrgConfigExperimentRole } from '@/types/auth';
import { useAtomValue } from 'jotai';
import { GlobalTicketFilter } from '../../types';
import { AgentType } from '@/app/(dashboard)/agents/types';
import { ExperimentVersion } from '@/types/comparison';

// Utility function to convert experiment status
const convertExperimentStatus = (status: string): string => {
  switch (status.toLowerCase()) {
    case 'not_started':
      return 'Inactive';
    case 'running':
      return 'Active';
    case 'inactive':
      return 'Paused';
    default:
      return status; // Return original status if no match
  }
};

interface ExperimentDropdownsProps {
  globalTicketFilter: GlobalTicketFilter;
  setGlobalTicketFilter: (updater: (prev: GlobalTicketFilter) => GlobalTicketFilter) => void;
  openDropdown: string | null;
  handleDropdownOpen: (dropdownName: string) => void;
  handleDropdownClose: () => void;
  isLoading: boolean;
  setIsEditMode: (mode: boolean) => void;
}

export const ExperimentDropdowns: React.FC<ExperimentDropdownsProps> = ({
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
  const isAgentSelected =
    globalTicketFilter.selected_agent_template_id || availableAgents.length === 1;

  // Filter experiments to only show those matching the current ticket medium AND selected agent template
  const filteredExperiments = React.useMemo(() => {
    const experiments =
      orgConfigs?.experiments?.filter(
        (exp) =>
          exp.ticket_medium === globalTicketFilter.ticket_medium ||
          exp.ticket_medium === AgentType.MULTI_MODAL.toLowerCase(),
      ) || [];

    // If no agent is selected, don't show any experiments
    if (!isAgentSelected) return [];

    // Get the selected agent template ID
    const selectedAgentTemplateId =
      globalTicketFilter.selected_agent_template_id ||
      (availableAgents.length === 1 ? availableAgents[0].agent_template_id : undefined);

    if (!selectedAgentTemplateId) return [];

    // Filter experiments to only include those that have agent versions matching the selected agent template
    return experiments.filter((experiment) => {
      const experimentVersions = orgConfigs?.experiment_agent_versions?.[experiment.experiment_id];
      if (!experimentVersions) return false;

      // Check if any agent version in this experiment matches the selected agent template
      return Object.values(experimentVersions).some(
        (version: ExperimentVersion) => version.agent_template_id === selectedAgentTemplateId,
      );
    });
  }, [
    orgConfigs?.experiments,
    orgConfigs?.experiment_agent_versions,
    globalTicketFilter.ticket_medium,
    globalTicketFilter.selected_agent_template_id,
    availableAgents,
    isAgentSelected,
  ]);

  // Determine if we should show experiment dropdowns
  // Show if agent is selected AND no agent versions are selected
  const shouldShowExperimentDropdowns =
    isAgentSelected &&
    (!globalTicketFilter.agent_versions || globalTicketFilter.agent_versions.length === 0);

  return (
    <>
      {/* Experiment Dropdown */}
      {filteredExperiments.length > 0 && shouldShowExperimentDropdowns && (
        <FilterDropdown
          label="Experiment"
          triggerClassName="w-auto px-3"
          disableTruncation={true}
          options={filteredExperiments.map((exp) => ({
            label: exp.experiment_name + ` (${convertExperimentStatus(exp.status)})`,
            value: exp.experiment_id,
          }))}
          selectedOptions={globalTicketFilter.experiment_ids || []}
          onOptionToggle={(experimentId: string) => {
            setIsEditMode(false);
            setGlobalTicketFilter((prev) => ({
              ...prev,
              experiment_ids: prev.experiment_ids?.includes(experimentId)
                ? [] // Clear selection if clicking the same item
                : [experimentId], // Select only this item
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
      {/* Agent Versions Dropdown - only show when experiments are selected */}
      {globalTicketFilter.experiment_ids &&
        globalTicketFilter.experiment_ids.length > 0 &&
        orgConfigs?.experiment_agent_versions && (
          <FilterDropdown
            triggerClassName="w-auto px-3"
            labelClassName="w-auto"
            disableTruncation={true}
            label="Agent Version"
            options={(() => {
              const options: { label: string; value: string }[] = [];
              const selectedAgentTemplateId =
                globalTicketFilter.selected_agent_template_id ||
                (availableAgents.length === 1 ? availableAgents[0].agent_template_id : undefined);

              globalTicketFilter.experiment_ids.forEach((experimentId: string) => {
                const experimentVersions = orgConfigs.experiment_agent_versions[experimentId];
                if (experimentVersions) {
                  Object.entries(experimentVersions).forEach(([version, config]) => {
                    // Only include versions that match the selected agent template
                    if (config.agent_template_id === selectedAgentTemplateId) {
                      const role =
                        config.role === OrgConfigExperimentRole.CONTROL ? 'Control' : 'Variant';
                      const isDraft = version === 'null' || version === 'None' || version === null;
                      const label = isDraft
                        ? `${role} - Draft (${config.traffic_percentage}%)`
                        : `${role} - Version ${version} (${config.traffic_percentage}%)`;
                      options.push({
                        label,
                        value: isDraft ? 'null' : version,
                      });
                    }
                  });
                }
              });
              return options;
            })()}
            selectedOptions={(globalTicketFilter.agent_versions || []).map((v) =>
              v === null ? 'null' : v.toString(),
            )}
            onOptionToggle={(agentVersionKey: string) => {
              setIsEditMode(false);
              const parsedValue = agentVersionKey === 'null' ? null : parseInt(agentVersionKey, 10);
              setGlobalTicketFilter((prev) => ({
                ...prev,
                agent_versions: prev.agent_versions?.some(
                  (v) => (v === null ? 'null' : v.toString()) === agentVersionKey,
                )
                  ? prev.agent_versions?.filter(
                      (v) => (v === null ? 'null' : v.toString()) !== agentVersionKey,
                    ) || []
                  : [...(prev.agent_versions || []), parsedValue],
              }));
            }}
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
