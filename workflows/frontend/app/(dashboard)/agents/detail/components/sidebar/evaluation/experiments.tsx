import { Button } from '@/components/ui/button';
import { selectedAgentAtom } from '@/jotai/agents';
import { useAtom } from 'jotai';
import { Plus, ExternalLink } from 'lucide-react';
import { Heading5 } from '@/components/typography/brand';
import { useState, useMemo } from 'react';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Experiment, ExperimentStatus, ExperimentAgent, Variant } from '../../../../types';
import {
  useExperiments,
  useCreateOrUpdateExperiment,
  useDeleteExperiment,
} from '../../../../page.state';
import { DynamicTable } from '@/components/tables/DynamicTable';
import { TicketCell } from '@/app/(dashboard)/tickets/components/tickets-table/components/ticket-cell';
import { Badge } from '@/components/ui/badge';
import { toast } from 'sonner';
import { CreateExperimentDialog } from './components/create-experiment-dialog';
import { UpdateExperimentDialog } from './components/update-experiment-dialog';
import { ActionConfirmationExperimentDialog } from './components/action-confirmation-experiment-dialog';
import { onlyAllowIntegers } from '@/app/utils/numbers/onlyAllowIntegers';
import useGetFullName from '@/hooks/auth/useGetFullName';
import useIsMemberRole from '@/hooks/auth/useIsMemberRole';

interface TableExperiment extends Experiment {
  think: boolean;
  actions?: {
    onEdit: () => void;
    onDelete?: (e: React.MouseEvent) => void;
    onActivate?: (e: React.MouseEvent) => void;
    onDeactivate?: (e: React.MouseEvent) => void;
    deleteText: string;
    editText: string;
    activateText?: string;
    deactivateText?: string;
  };
}

// Helper to get dropdown options without duplicates, but always include the current selection
export const getAgentOptions = (
  currentId: string,
  allAgents: ExperimentAgent[],
  selectedIds: string[],
) => {
  return allAgents.filter((agent) => agent.id === currentId || !selectedIds.includes(agent.id));
};

export const hasDuplicateAgents = (control_agent: Variant, variants: Variant[]) => {
  const agents = [control_agent, ...variants].filter((agent) => agent); // Remove nulls
  const ids = agents.map((agent) => agent.agent_id);

  // Check if any ID appears more than once
  return ids.some((id, index) => ids.indexOf(id) !== index);
};

const Experiments = () => {
  const isMember = useIsMemberRole();
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const [activeTab, setActiveTab] = useState<ExperimentStatus>(ExperimentStatus.RUNNING);
  const [isCreateDialogOpen, setIsCreateDialogOpen] = useState(false);
  const [selectedExperiment, setSelectedExperiment] = useState<Experiment | null>(null);
  const [isActionDialogOpen, setIsActionDialogOpen] = useState(false);
  const [actionType, setActionType] = useState<'pause' | 'delete' | 'start' | null>(null);
  const [experimentToAction, setExperimentToAction] = useState<Experiment | null>(null);
  const fullName = useGetFullName();
  const [newExperiment, setNewExperiment] = useState<Experiment>({
    id: '',
    agent_template_id: '',
    status: ExperimentStatus.INACTIVE,
    experiment_id: '',
    name: '',
    description: '',
    control_agent: { agent_id: '', percentage: 80 } as Variant,
    variants: [] as Variant[],
  });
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

  // Fetch experiments based on active tab
  const { data: experimentsInfo, isLoading } = useExperiments(
    selectedAgent?.agent_template.id || '',
  );

  const otherRunningExperiment = (experimentsInfo?.active_experiments?.length ?? 0) > 0;

  const createOrUpdateExperiment = useCreateOrUpdateExperiment();
  const deleteExperiment = useDeleteExperiment();

  // When opening the edit dialog, save initial variant agent IDs
  const handleExperimentClick = (experiment: Experiment) => {
    // Find the experiment in the appropriate list based on its status
    const fullExperiment =
      experiment.status === ExperimentStatus.RUNNING
        ? experimentsInfo?.active_experiments.find((exp) => exp.id === experiment.id)
        : experimentsInfo?.inactive_experiments.find((exp) => exp.id === experiment.id);

    if (fullExperiment) {
      setSelectedExperiment({
        id: fullExperiment.id,
        agent_template_id: selectedAgent?.agent_template.id || '',
        name: fullExperiment.name,
        description: fullExperiment.description,
        status: fullExperiment.status as ExperimentStatus,
        control_agent: {
          agent_id: fullExperiment.control_agent.agent_id,
          percentage: fullExperiment.control_agent.percentage,
        },
        variants: fullExperiment.variants.map((variant) => ({
          agent_id: variant.agent_id,
          percentage: variant.percentage,
        })),
        experiment_id: fullExperiment.id,
      });

      const agentIds = [fullExperiment.control_agent, ...fullExperiment.variants].map(
        (v) => v.agent_id,
      );
      const agents = (experimentsInfo?.all_agents || []).filter((agent) =>
        agentIds.includes(agent.id),
      );
    }
  };

  // When opening the create dialog, clear initial variant agent IDs
  const handleCreateExperiment = () => {
    setIsCreateDialogOpen(true);
    setNewExperiment({
      id: '',
      agent_template_id: '',
      status: ExperimentStatus.INACTIVE,
      experiment_id: '',
      name: '',
      description: '',
      control_agent: { agent_id: '', percentage: 80 },
      variants: [{ agent_id: '', percentage: 20 }],
    });
  };

  const handleSaveForLater = async () => {
    if (!selectedAgent?.agent_template.id || isNewExperimentDisabled) return;

    const experiment: Experiment = {
      id: '', // This will be set by the backend
      agent_template_id: selectedAgent.agent_template.id,
      name: newExperiment.name,
      description: newExperiment.description,
      control_agent: newExperiment.control_agent,
      variants: newExperiment.variants,
      status: ExperimentStatus.NOT_STARTED,
      experiment_id: '', // This will be set by the backend
    };

    try {
      await createOrUpdateExperiment.mutateAsync({ experiment, fullName });
      setIsCreateDialogOpen(false);
      setNewExperiment({
        id: '',
        agent_template_id: '',
        status: ExperimentStatus.INACTIVE,
        experiment_id: '',
        name: '',
        description: '',
        control_agent: { agent_id: '', percentage: 80 },
        variants: [],
      });
      setActiveTab(ExperimentStatus.INACTIVE);
      toast.success('Experiment saved successfully');
    } catch (error) {
      console.error('Failed to save experiment:', error);
      toast.error('Failed to save experiment');
    }
  };

  const addVariant = () => {
    setNewExperiment((prev) => {
      const newVariants = [...prev.variants, { agent_id: '', percentage: 0 }];

      // Update the last variant with the remaining percentage
      newVariants[newVariants.length - 1].percentage = 0;

      return {
        ...prev,
        variants: newVariants,
      };
    });
  };

  const removeVariant = (index: number) => {
    setNewExperiment((prev) => {
      const newVariants = prev.variants.filter((_, i) => i !== index);
      // When removing a variant, its percentage goes back to the control agent
      return {
        ...prev,
        variants: newVariants,
      };
    });
  };

  const updateVariant = (index: number, field: keyof Variant, value: string | number) => {
    setNewExperiment((prev) => {
      if (field === 'percentage') {
        const newPercentage = onlyAllowIntegers(value);

        // Update the variant's percentage
        const newVariants = prev.variants.map((v, i) =>
          i === index ? { ...v, percentage: newPercentage } : v,
        );

        return {
          ...prev,
          variants: newVariants,
        };
      } else {
        // For agent_id updates, ensure value is a string
        const stringValue = String(value);
        return {
          ...prev,
          variants: prev.variants.map((v, i) => (i === index ? { ...v, [field]: stringValue } : v)),
        };
      }
    });
  };

  const handlePauseExperiment = async () => {
    if (!experimentToAction) return;
    try {
      await createOrUpdateExperiment.mutateAsync({
        experiment: {
          ...experimentToAction,
          status: ExperimentStatus.INACTIVE,
        },
        fullName: fullName,
      });
      setIsActionDialogOpen(false);
      setExperimentToAction(null);
      setActiveTab(ExperimentStatus.INACTIVE);
      if (selectedAgent) {
        setSelectedAgent({
          ...selectedAgent,
          experiment: {
            ...selectedAgent.experiment,
            traffic_percentage: selectedAgent.is_live ? 100 : 0,
          },
          agent_template: {
            ...selectedAgent.agent_template,
            is_an_experiment_active: false,
          },
        });
      }
      toast.success('Experiment paused successfully');
    } catch (error) {
      console.error('Failed to pause experiment:', error);
      toast.error('Failed to pause experiment');
    }
  };

  const handleStartExperiment = async (experiment: Experiment) => {
    if (otherRunningExperiment) {
      setActionType('start');
      setExperimentToAction(experiment);
      setIsActionDialogOpen(true);
      return;
    }
    try {
      await createOrUpdateExperiment.mutateAsync({
        experiment: {
          ...experiment,
          status: ExperimentStatus.RUNNING,
        },
        fullName: fullName,
      });

      if (selectedAgent) {
        // Update selected agent's traffic percentage if it's part of the experiment
        const isControlAgent = experiment.control_agent.agent_id === selectedAgent.id;
        const isVariantAgent = experiment.variants.some((v) => v.agent_id === selectedAgent.id);

        if (isControlAgent || isVariantAgent) {
          const trafficPercentage = isControlAgent
            ? experiment.control_agent.percentage
            : experiment.variants.find((v) => v.agent_id === selectedAgent.id)?.percentage || 0;

          setSelectedAgent({
            ...selectedAgent,
            experiment: {
              ...selectedAgent.experiment,
              traffic_percentage: trafficPercentage,
            },
            agent_template: {
              ...selectedAgent.agent_template,
              is_an_experiment_active: true,
            },
          });
        } else {
          setSelectedAgent({
            ...selectedAgent,
            experiment: {
              ...selectedAgent.experiment,
              traffic_percentage: 0,
            },
            agent_template: {
              ...selectedAgent.agent_template,
              is_an_experiment_active: true,
            },
          });
        }
      }

      setActiveTab(ExperimentStatus.RUNNING);
      toast.success('Experiment started successfully');
    } catch (error) {
      console.error('Failed to start experiment:', error);
      toast.error('Failed to start experiment');
    }
  };

  const handleDeleteExperiment = async () => {
    if (!experimentToAction) return;
    try {
      await deleteExperiment.mutateAsync(experimentToAction.id);
      setIsActionDialogOpen(false);
      setExperimentToAction(null);

      if (selectedAgent) {
        setSelectedAgent({
          ...selectedAgent,
          experiment: {
            ...selectedAgent.experiment,
            traffic_percentage: selectedAgent.is_live ? 100 : 0,
          },
        });
      }
      toast.success('Experiment deleted successfully');
    } catch (error) {
      console.error('Failed to delete experiment:', error);
      toast.error('Failed to delete experiment');
    }
  };

  const updateEditVariant = (index: number, field: string, value: string | number) => {
    setSelectedExperiment((prev) => {
      if (!prev) return prev;
      const newVariants = [...prev.variants];
      if (field === 'secondaryValue') {
        const newPercentage = onlyAllowIntegers(value);

        newVariants[index] = {
          ...newVariants[index],
          percentage: newPercentage,
        };
      } else if (field === 'primaryValue') {
        newVariants[index] = {
          ...newVariants[index],
          agent_id: String(value),
        };
      }
      return {
        ...prev,
        variants: newVariants,
      };
    });
  };

  const removeEditVariant = (index: number) => {
    setSelectedExperiment((prev) => {
      if (!prev) return prev;
      const newVariants = prev.variants.filter((_, i) => i !== index);
      return {
        ...prev,
        variants: newVariants,
      };
    });
  };

  const addEditVariant = () => {
    setSelectedExperiment((prev) => {
      if (!prev) return prev;
      return {
        ...prev,
        variants: [...prev.variants, { agent_id: '', percentage: 0 }],
      };
    });
  };

  const handleUpdateExperiment = async () => {
    if (!selectedExperiment) return;
    try {
      await createOrUpdateExperiment.mutateAsync({
        experiment: {
          ...selectedExperiment,
        },
        fullName: fullName,
      });
      setSelectedExperiment(null);
      toast.success('Experiment saved');
    } catch (error) {
      console.error('Failed to update experiment:', error);
      toast.error('Failed to save and start experiment');
    }
  };

  // Format the experiments data for the table
  const tableData: TableExperiment[] = useMemo(() => {
    const experiments =
      activeTab === ExperimentStatus.RUNNING
        ? experimentsInfo?.active_experiments || []
        : experimentsInfo?.inactive_experiments || [];

    return experiments.map((experiment) => {
      const baseData = {
        ...experiment,
        think: true,
      };

      // Only add actions if not a member
      if (!isMember) {
        return {
          ...baseData,
          actions: {
            onEdit: () => handleExperimentClick(experiment),
            onDelete:
              experiment.status !== ExperimentStatus.RUNNING
                ? (e: React.MouseEvent) => {
                    e.stopPropagation();
                    setActionType('delete');
                    setExperimentToAction(experiment);
                    setIsActionDialogOpen(true);
                  }
                : undefined,
            onActivate:
              experiment.status !== ExperimentStatus.RUNNING
                ? (e: React.MouseEvent) => {
                    e.stopPropagation();
                    handleStartExperiment(experiment);
                  }
                : undefined,
            onDeactivate:
              experiment.status === ExperimentStatus.RUNNING
                ? (e: React.MouseEvent) => {
                    e.stopPropagation();
                    setActionType('pause');
                    setExperimentToAction(experiment);
                    setIsActionDialogOpen(true);
                  }
                : undefined,
            deleteText: 'Delete experiment',
            editText: 'Edit experiment',
            activateText: 'Activate experiment',
            deactivateText: 'Pause experiment',
          },
        };
      }

      return baseData;
    });
  }, [
    experimentsInfo?.active_experiments,
    experimentsInfo?.inactive_experiments,
    activeTab,
    handleStartExperiment,
    isMember,
  ]);

  const columns = useMemo(
    () => [
      { key: 'name', header: 'Name' },
      { key: 'description', header: 'Description' },
      {
        key: 'status',
        header: 'Status',
        render: (value: ExperimentStatus) => (
          <Badge
            variant={
              value === ExperimentStatus.RUNNING
                ? 'success'
                : value === ExperimentStatus.INACTIVE
                  ? 'destructive'
                  : 'secondary'
            }
          >
            {value}
          </Badge>
        ),
      },
      ...(isMember
        ? []
        : [
            { key: 'actions', header: '', width: '15%', isHidden: true },
            { key: 'think', header: '', width: '5%', isHidden: true },
          ]),
    ],
    [isMember],
  );

  return (
    <div className="flex flex-col h-screen w-full">
      <div className="h-[calc(100vh-134px)] overflow-hidden flex flex-col mt-1">
        <div>
          <Heading5 subheader={'Confidently deploy the best AI agents with A/B testing'}>
            Experiments
          </Heading5>
        </div>

        <div className="flex flex-col flex-grow h-[calc(100vh-300px)] my-4">
          <Tabs
            value={activeTab}
            onValueChange={(value) => setActiveTab(value as ExperimentStatus)}
            className="flex flex-col h-full"
          >
            <div className="flex items-center justify-between">
              <div>
                <TabsList className="bg-transparent flex w-full gap-4 mb-2">
                  <TabsTrigger
                    value={ExperimentStatus.RUNNING}
                    className="text-primary data-[state=active]:border-b-2 data-[state=active]:border-primary data-[state=active]:text-primary data-[state=active]:shadow-none bg-transparent px-1 rounded-none"
                  >
                    Active experiment
                  </TabsTrigger>
                  <TabsTrigger
                    value={ExperimentStatus.INACTIVE}
                    className="text-primary data-[state=active]:border-b-2 data-[state=active]:border-primary data-[state=active]:text-primary data-[state=active]:shadow-none bg-transparent px-1 rounded-none"
                  >
                    Inactive experiments
                  </TabsTrigger>
                </TabsList>
              </div>

              <div className="flex items-center gap-2 mb-2">
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={handleCreateExperiment}
                  className="gap-1"
                  disabled={isMember}
                >
                  <Plus className="h-4 w-4" />
                  Create experiment
                </Button>
              </div>
            </div>

            <TabsContent value={ExperimentStatus.RUNNING} className="h-full mt-0">
              <DynamicTable
                data={tableData}
                columns={columns}
                isLoading={isLoading}
                onRowClick={handleExperimentClick}
                CellComponent={(props) => (
                  <TicketCell
                    {...props}
                    iconProps={
                      props.cellKey === 'think'
                        ? {
                            icon: ExternalLink,
                            className: 'text-secondary',
                          }
                        : undefined
                    }
                  />
                )}
                emptyState={{
                  header: 'No active experiments',
                  description: 'Create a new experiment to get started',
                }}
              />
            </TabsContent>

            <TabsContent value={ExperimentStatus.INACTIVE} className="h-full mt-0">
              <DynamicTable
                data={tableData}
                columns={columns}
                isLoading={isLoading}
                onRowClick={handleExperimentClick}
                CellComponent={(props) => (
                  <TicketCell
                    {...props}
                    iconProps={
                      props.cellKey === 'think'
                        ? {
                            icon: ExternalLink,
                            className: 'text-secondary',
                          }
                        : undefined
                    }
                  />
                )}
                emptyState={{
                  header: 'No inactive experiments',
                  description: 'Inactive experiments will appear here',
                }}
              />
            </TabsContent>
          </Tabs>
        </div>
      </div>

      {/* Create Experiment Dialog */}
      <CreateExperimentDialog
        isCreateDialogOpen={isCreateDialogOpen}
        setIsCreateDialogOpen={setIsCreateDialogOpen}
        newExperiment={newExperiment}
        setNewExperiment={setNewExperiment}
        updateVariant={updateVariant}
        removeVariant={removeVariant}
        addVariant={addVariant}
        handleSaveForLater={handleSaveForLater}
      />

      {/* View/Edit Experiment Dialog */}
      <UpdateExperimentDialog
        selectedExperiment={selectedExperiment}
        setSelectedExperiment={setSelectedExperiment}
        updateVariant={updateEditVariant}
        removeVariant={removeEditVariant}
        addVariant={addEditVariant}
        handleSaveForLater={handleUpdateExperiment}
      />

      {/* Action Confirmation Dialog */}
      <ActionConfirmationExperimentDialog
        isActionDialogOpen={isActionDialogOpen}
        setIsActionDialogOpen={setIsActionDialogOpen}
        actionType={actionType as 'start' | 'delete' | 'pause'}
        experimentToAction={experimentToAction}
        handlePauseExperiment={handlePauseExperiment}
        handleDeleteExperiment={handleDeleteExperiment}
        isLoading={deleteExperiment.isPending}
      />
    </div>
  );
};

export default Experiments;
