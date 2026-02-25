import { Button } from '@/components/ui/button';
import { BodySmall } from '@/components/typography/brand';
import type { Experiment, ExperimentAgent, Variant } from '../../../../../types';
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
import { onlyAllowIntegers } from '@/app/utils/numbers/onlyAllowIntegers';
import useIsMemberRole from '@/hooks/auth/useIsMemberRole';

interface CreateExperimentDialogProps {
  isCreateDialogOpen: boolean;
  setIsCreateDialogOpen: (open: boolean) => void;
  newExperiment: Experiment;
  setNewExperiment: React.Dispatch<React.SetStateAction<Experiment>>;
  updateVariant: (index: number, field: keyof Variant, value: string | number) => void;
  removeVariant: (index: number) => void;
  addVariant: () => void;
  handleSaveForLater: () => Promise<void>;
}

export const CreateExperimentDialog = ({
  isCreateDialogOpen,
  setIsCreateDialogOpen,
  newExperiment,
  setNewExperiment,
  updateVariant,
  removeVariant,
  addVariant,
  handleSaveForLater,
}: CreateExperimentDialogProps) => {
  const isMember = useIsMemberRole();
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);

  // Fetch experiments based on active tab
  const { data: experimentsInfo, isLoading } = useExperiments(
    selectedAgent?.agent_template.id || '',
  );

  // In CREATE dialog control agent dropdown
  const selectedVariantIds = newExperiment ? newExperiment.variants.map((v) => v.agent_id) : [];
  const controlAgentId = newExperiment.control_agent.agent_id;
  const allAgents = experimentsInfo?.all_agents || [];

  const isNewExperimentPercentageValid =
    newExperiment.variants.reduce((sum, v) => sum + v.percentage, 0) +
      newExperiment.control_agent.percentage ===
    100;

  const isNewTrafficPercentage100 =
    newExperiment?.variants.reduce((sum, v) => sum + Number(v?.percentage), 0) +
      newExperiment.control_agent.percentage ===
    100;

  const isNewExperimentDisabled =
    newExperiment.name.length < 4 ||
    newExperiment.control_agent.agent_id === '' ||
    newExperiment.control_agent.percentage === 0 ||
    newExperiment.variants.length === 0 ||
    newExperiment.variants.some((v) => v.agent_id === '' || v.percentage === 0) ||
    !isNewTrafficPercentage100 ||
    hasDuplicateAgents(newExperiment.control_agent, newExperiment.variants);

  return (
    <Dialog open={isCreateDialogOpen} onOpenChange={setIsCreateDialogOpen}>
      <DialogContent className="sm:max-w-[600px]">
        <DialogHeader>
          <DialogTitle>Create draft experiment</DialogTitle>
          <BodySmall isSecondary={true}>
            Create a new A/B test experiment by selecting a control agent and variants.
          </BodySmall>
        </DialogHeader>
        <div className="grid py-4 border-t">
          <div className="grid gap-2">
            <Input
              value={newExperiment.name}
              onChange={(e) =>
                setNewExperiment((prev: Experiment) => ({
                  ...prev,
                  name: e.target.value,
                }))
              }
              placeholder="Name your experiment*"
              className="text-lg text-primary bg-transparent border-none focus-visible:ring-0 focus-visible:ring-offset-0 p-0 w-full"
            />
            <Textarea
              value={newExperiment.description}
              onChange={(e) =>
                setNewExperiment((prev: Experiment) => ({
                  ...prev,
                  description: e.target.value,
                }))
              }
              maxLength={300}
              placeholder="The goal of this experiment is..."
              className={`bg-transparent border-none resize-none focus-visible:ring-0 focus-visible:ring-offset-0 p-0 pr-4 w-full overflow-hidden mb-0 ${
                newExperiment.description ? 'text-primary' : 'text-placeholder'
              }`}
            />
          </div>
          <div className="grid gap-2 pt-0">
            <StackedInputs
              items={[
                {
                  primaryValue: newExperiment.control_agent.agent_id,
                  secondaryValue: newExperiment.control_agent.percentage.toString(),
                },
              ]}
              onItemChange={(index, field, value) => {
                if (field === 'primaryValue') {
                  setNewExperiment((prev: Experiment) => ({
                    ...prev,
                    control_agent: {
                      ...prev.control_agent,
                      agent_id: String(value),
                    },
                  }));
                } else {
                  setNewExperiment((prev: Experiment) => ({
                    ...prev,
                    control_agent: {
                      ...prev.control_agent,
                      percentage: onlyAllowIntegers(value),
                    },
                  }));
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
                controlAgentId,
                allAgents,
                selectedVariantIds,
              ).map((agent: ExperimentAgent) => ({
                value: agent.id,
                label: `v${agent.version}`,
              }))}
              disableFirstRemoveButton={true}
              disableAddButton={true}
            />
          </div>
          <div className="grid gap-2 mt-8">
            <StackedInputs
              items={newExperiment.variants.map((variant) => ({
                primaryValue: variant.agent_id,
                secondaryValue: variant.percentage.toString(),
              }))}
              onItemChange={(index, field, value) => {
                if (field === 'primaryValue') {
                  // If the new variant was a control agent, update control agent
                  if (value === controlAgentId) {
                    setNewExperiment((prev: Experiment) => ({
                      ...prev,
                      control_agent: {
                        ...prev.control_agent,
                        agent_id: value,
                      },
                    }));
                  } else {
                    updateVariant(index, 'agent_id', value);
                  }
                } else {
                  const newPercentage = Number(value);
                  updateVariant(index, 'percentage', newPercentage);
                }
              }}
              onItemRemove={(index) => {
                if (newExperiment.variants.length > 1) {
                  removeVariant(index);
                }
              }}
              onItemAdd={() => addVariant()}
              primaryLabel="Agent variants"
              secondaryLabel="Percentage"
              primaryPlaceholder="Select variant agent"
              secondaryPlaceholder="%"
              primaryWidth="flex-1"
              secondaryWidth="w-24"
              primaryInputType="select"
              secondaryInputType="text"
              primarySelectOptions={(rowIdx, item) => {
                const otherSelected = newExperiment?.variants
                  .map((v, i) => (i !== rowIdx ? v.agent_id : null))
                  .filter(Boolean) as string[];
                return getAgentOptions(item.primaryValue, allAgents, [
                  newExperiment?.control_agent.agent_id || '',
                  ...(otherSelected || []),
                ]).map((agent: ExperimentAgent) => ({
                  value: agent.id,
                  label: `v${agent.version}`,
                }));
              }}
              disableAddButton={
                newExperiment.variants.some((agent) => agent.agent_id === '') ||
                newExperiment.variants.length + 1 === allAgents?.length
              }
              disableFirstRemoveButton={(newExperiment.variants?.length || 0) <= 1}
            />
          </div>
          <div className="grid gap-2 border-t mt-4 pt-4 w-[490px]">
            <div
              className={`flex items-center justify-between ${!isNewExperimentPercentageValid && 'text-destructive'}`}
            >
              <BodySmall>Total</BodySmall>
              <BodySmall className="w-24 pl-4">
                {newExperiment.variants.reduce((sum, v) => sum + v.percentage, 0) +
                  newExperiment.control_agent.percentage}
                %
              </BodySmall>
            </div>
          </div>
        </div>
        <DialogFooter className="mt-4">
          <Button variant="none" onClick={() => setIsCreateDialogOpen(false)}>
            Cancel
          </Button>
          <Button
            variant="default"
            onClick={handleSaveForLater}
            disabled={isNewExperimentDisabled || isMember}
          >
            Create draft experiment
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};
