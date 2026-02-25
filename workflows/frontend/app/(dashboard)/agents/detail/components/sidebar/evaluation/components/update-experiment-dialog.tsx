import { Button } from '@/components/ui/button';
import { BodySmall } from '@/components/typography/brand';
import { ExperimentStatus, type Experiment, type ExperimentAgent } from '../../../../../types';
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { StackedInputs } from '@/components/inputs/StackedInputs';
import { getAgentOptions, hasDuplicateAgents } from '../experiments';
import { useExperiments } from '@/app/(dashboard)/agents/page.state';
import { useAtom } from 'jotai';
import { selectedAgentAtom } from '@/jotai/agents';
import { useMemo } from 'react';
import { onlyAllowIntegers } from '@/app/utils/numbers/onlyAllowIntegers';
import useIsMemberRole from '@/hooks/auth/useIsMemberRole';

interface UpdateExperimentDialogProps {
  selectedExperiment: Experiment | null;
  setSelectedExperiment: React.Dispatch<React.SetStateAction<Experiment | null>>;
  updateVariant: (index: number, field: string, value: string | number) => void;
  removeVariant: (index: number) => void;
  addVariant: () => void;
  handleSaveForLater: () => Promise<void>;
}

export const UpdateExperimentDialog = ({
  selectedExperiment,
  setSelectedExperiment,
  updateVariant,
  removeVariant,
  addVariant,
  handleSaveForLater,
}: UpdateExperimentDialogProps) => {
  const isMember = useIsMemberRole();
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const { data: experimentsInfo } = useExperiments(selectedAgent?.agent_template.id || '');
  const allAgents = experimentsInfo?.all_agents || [];

  const otherRunningExperiment = (experimentsInfo?.active_experiments?.length ?? 0) > 0;

  const isEditingActiveExperiment =
    selectedExperiment &&
    (experimentsInfo?.active_experiments || []).some((exp) => exp.id === selectedExperiment.id);
  const showPauseMessage = otherRunningExperiment && !isEditingActiveExperiment;

  // In UPDATE dialog control agent dropdown
  const selectedEditVariantIds = selectedExperiment
    ? selectedExperiment.variants.map((v) => v.agent_id)
    : [];
  const controlEditAgentId = selectedExperiment?.control_agent.agent_id || '';

  const isSelectedExperimentPercentageValid =
    selectedExperiment &&
    selectedExperiment.variants.reduce((sum, v) => sum + v.percentage, 0) +
      selectedExperiment.control_agent.percentage ===
      100;

  // Validation for edit dialog
  const isEditDialogDisabled = useMemo(() => {
    if (!selectedExperiment) return true;

    const isNameValid = selectedExperiment.name.length >= 4;
    const isControlAgentValid = selectedExperiment.control_agent.agent_id !== '';
    const isControlPercentageValid = selectedExperiment.control_agent.percentage > 0;
    const hasVariants = selectedExperiment.variants.length > 0;
    const areVariantsValid = selectedExperiment.variants.every(
      (v) => v.agent_id !== '' && v.percentage > 0,
    );
    const isDuplicateAgents = hasDuplicateAgents(
      selectedExperiment.control_agent,
      selectedExperiment.variants,
    );

    const isTrafficPercentageValid =
      selectedExperiment.variants.reduce((sum, v) => sum + v.percentage, 0) +
        selectedExperiment.control_agent.percentage ===
      100;

    if (selectedExperiment.status === ExperimentStatus.NOT_STARTED) {
      return (
        !isNameValid ||
        !isControlAgentValid ||
        !isControlPercentageValid ||
        !hasVariants ||
        !areVariantsValid ||
        !isTrafficPercentageValid ||
        isDuplicateAgents
      );
    }

    // For RUNNING and INACTIVE, we only need to validate description and traffic percentage
    return (
      !isControlPercentageValid ||
      !areVariantsValid ||
      !isTrafficPercentageValid ||
      isDuplicateAgents
    );
  }, [selectedExperiment]);

  return (
    <Dialog open={!!selectedExperiment} onOpenChange={() => setSelectedExperiment(null)}>
      <DialogContent className="sm:max-w-[600px]">
        <DialogHeader>
          <DialogTitle>Edit Experiment</DialogTitle>
          <BodySmall isSecondary={true}>
            Edit your experiment settings and control agent configuration.
            <span></span>
          </BodySmall>
          {showPauseMessage && (
            <div className="text-destructive text-xs">
              Note: You must pause the currently running experiment before starting another.
            </div>
          )}
        </DialogHeader>
        <div className="grid py-4 border-t">
          <div className="grid gap-2">
            <Input
              value={selectedExperiment?.name || ''}
              onChange={(e) => {
                if (selectedExperiment) {
                  setSelectedExperiment({
                    ...selectedExperiment,
                    name: e.target.value,
                  });
                }
              }}
              placeholder="Name your experiment*"
              className="text-lg text-primary bg-transparent border-none focus-visible:ring-0 focus-visible:ring-offset-0 p-0 w-full"
              disabled={selectedExperiment?.status !== ExperimentStatus.NOT_STARTED}
            />
            <Textarea
              value={selectedExperiment?.description || ''}
              onChange={(e) => {
                if (selectedExperiment) {
                  setSelectedExperiment({
                    ...selectedExperiment,
                    description: e.target.value,
                  });
                }
              }}
              maxLength={300}
              placeholder="The goal of this experiment is..."
              className={`bg-transparent border-none resize-none focus-visible:ring-0 focus-visible:ring-offset-0 p-0 pr-4 w-full overflow-hidden mb-0 ${
                selectedExperiment?.description ? 'text-primary' : 'text-placeholder'
              }`}
            />
          </div>
          <div className="grid gap-2 pt-0">
            <StackedInputs
              items={[
                {
                  primaryValue: selectedExperiment?.control_agent.agent_id || '',
                  secondaryValue: selectedExperiment?.control_agent.percentage.toString() || '',
                },
              ]}
              onItemChange={(index, field, value) => {
                if (selectedExperiment) {
                  if (field === 'primaryValue') {
                    setSelectedExperiment({
                      ...selectedExperiment,
                      control_agent: {
                        ...selectedExperiment.control_agent,
                        agent_id: String(value),
                      },
                    });
                  } else {
                    setSelectedExperiment({
                      ...selectedExperiment,
                      control_agent: {
                        ...selectedExperiment.control_agent,
                        percentage: onlyAllowIntegers(value),
                      },
                    });
                  }
                }
              }}
              onItemRemove={() => {}}
              primaryLabel="Control Agent"
              secondaryLabel="Percentage"
              primaryPlaceholder="Select control agent"
              secondaryPlaceholder="%"
              primaryWidth="flex-1"
              secondaryWidth="w-24"
              primaryInputType="select"
              secondaryInputType="text"
              primarySelectOptions={getAgentOptions(
                controlEditAgentId,
                allAgents,
                selectedEditVariantIds,
              ).map((agent: ExperimentAgent) => ({
                value: agent.id,
                label: `v${agent.version}`,
              }))}
              disablePrimaryInput={selectedExperiment?.status !== ExperimentStatus.NOT_STARTED}
              disableFirstRemoveButton={true}
            />
          </div>
          <div className="grid gap-2 mt-8">
            <StackedInputs
              items={
                selectedExperiment?.variants.map((variant) => ({
                  primaryValue: variant.agent_id,
                  secondaryValue: variant.percentage.toString(),
                })) || []
              }
              onItemChange={updateVariant}
              onItemRemove={removeVariant}
              onItemAdd={addVariant}
              primaryLabel="Agent variants"
              secondaryLabel="Percentage"
              primaryPlaceholder="Select variant agent"
              secondaryPlaceholder="%"
              primaryWidth="flex-1"
              secondaryWidth="w-24"
              primaryInputType="select"
              secondaryInputType="text"
              primarySelectOptions={(rowIdx, item) => {
                const otherSelected = selectedExperiment?.variants
                  .map((v, i) => (i !== rowIdx ? v.agent_id : null))
                  .filter(Boolean) as string[];
                return getAgentOptions(item.primaryValue, allAgents, [
                  selectedExperiment?.control_agent.agent_id || '',
                  ...(otherSelected || []),
                ]).map((agent: ExperimentAgent) => ({
                  value: agent.id,
                  label: `v${agent.version}`,
                }));
              }}
              disableAddButton={
                selectedExperiment?.variants.some((agent) => agent.agent_id === '') ||
                (selectedExperiment?.variants?.length || 0) + 1 === allAgents?.length
              }
              disableFirstRemoveButton={(selectedExperiment?.variants?.length || 0) <= 1}
            />
          </div>
          <div className="grid gap-2 border-t mt-4 pt-4 w-[490px]">
            <div
              className={`flex items-center justify-between ${!isSelectedExperimentPercentageValid && 'text-destructive'}`}
            >
              <BodySmall>Total</BodySmall>
              <BodySmall className="w-24 pl-4">
                {selectedExperiment &&
                  selectedExperiment.variants.reduce((sum, v) => sum + v.percentage, 0) +
                    selectedExperiment.control_agent.percentage}
                %
              </BodySmall>
            </div>
          </div>
        </div>
        <DialogFooter className="mt-4">
          <Button variant="none" onClick={() => setSelectedExperiment(null)}>
            Cancel
          </Button>
          <Button
            onClick={handleSaveForLater}
            disabled={isEditDialogDisabled || isMember} // keep if you want to disable
          >
            Update experiment
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};
