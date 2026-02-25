import { useState, useEffect } from 'react';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
} from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import {
  Select,
  SelectItem,
  SelectTrigger,
  SelectContent,
  SelectValue,
  SelectSeparator,
} from '@/components/ui/select';
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover';
import {
  Command,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
} from '@/components/ui/command';
import { ScrollArea } from '@/components/ui/scroll-area';
import { ChevronsUpDown, Check } from 'lucide-react';
import { cn } from '@/lib/utils';
import { useAtomValue } from 'jotai';
import { activeOrgIdAtom, activeOrgTokenAtom } from '@/jotai/auth';
import { globalTicketFilterAtom } from '@/jotai/dashboard';
import { toast } from 'sonner';
import {
  RunPeriod,
  TicketMedium,
  InsightType,
  isClarifyResponse,
  CreateInsightPayload,
  TicketFilterConfig,
  OrgInsightItem,
  InsightImprovementDirection,
} from '../types';
import { createInsight, updateInsight } from '../actions';
import { getAllAgentTemplates } from '../../agents/actions';
import { Alert } from '@/components/ui/alert';
import { Switch } from '@/components/ui/switch';
import { AgentTemplate, SortBy, SortOrder } from '../../agents/types';
import useIsUserInGiga from '@/hooks/auth/useIsGigaEmployee';
import { useActiveTeamHeader } from '@/hooks/useTeams';

// -----------------------------------------------------------------------------
// Props
// -----------------------------------------------------------------------------
export type InsightFormModalProps = {
  mode: 'create' | 'edit';
  open: boolean;
  onOpenChange: (v: boolean) => void;
  onSuccess: () => void;
  defaultValues?: Partial<OrgInsightItem>;
  insightId?: string;
};

export const InsightFormModal = ({
  mode,
  open,
  onOpenChange,
  onSuccess,
  defaultValues,
  insightId,
}: InsightFormModalProps) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const orgId = useAtomValue(activeOrgIdAtom) ?? '';
  const isUserInGiga = useIsUserInGiga();
  const activeTeamId = useActiveTeamHeader();

  // ----------------------------------------------------------------------
  // Local state – initialise from defaults when in edit mode
  // ----------------------------------------------------------------------

  const [name, setName] = useState(defaultValues?.name ?? '');
  const [description, setDescription] = useState(defaultValues?.description ?? '');
  // Derive ticket medium: use value from global filter when creating, or keep existing when editing
  const globalTicketFilter = useAtomValue(globalTicketFilterAtom);
  const ticketMedium: TicketMedium =
    mode === 'edit'
      ? ((defaultValues?.ticket_medium as TicketMedium) ?? TicketMedium.VOICE)
      : globalTicketFilter.ticket_medium;
  const [sampleSize, setSampleSize] = useState(defaultValues?.sample_size ?? 3000);
  const [runPeriod, setRunPeriod] = useState<RunPeriod>(
    (defaultValues?.run_period as RunPeriod) ?? RunPeriod.DAILY,
  );
  const [insightType, setInsightType] = useState<InsightType>(
    // Infer from default ticket_filter_config if provided
    defaultValues?.ticket_filter_config?.type ?? InsightType.STATIC,
  );
  const [elasticFilterRaw, setElasticFilterRaw] = useState(
    JSON.stringify(defaultValues?.ticket_filter_config?.elastic_filter ?? {}, null, 0),
  );
  const [llmFilterPrompt, setLlmFilterPrompt] = useState(() => {
    const cfg = defaultValues?.ticket_filter_config;
    return cfg?.type === InsightType.DYNAMIC ? cfg.llm_based_filter : '';
  });
  const [filterError, setFilterError] = useState<string | null>(null);
  const [whatUserWants, setWhatUserWants] = useState(
    defaultValues?.what_does_user_want_to_know ?? defaultValues?.objective ?? '',
  );
  const [clarifyQuestion, setClarifyQuestion] = useState<string | null>(null);
  const [clarifyAttempts, setClarifyAttempts] = useState(0);
  const [submitting, setSubmitting] = useState(false);
  const [clusterEnabled, setClusterEnabled] = useState(
    defaultValues?.cluster_config?.enabled ?? true,
  );

  // Improvement direction state
  const [improvementDirection, setImprovementDirection] = useState<InsightImprovementDirection>(
    (defaultValues?.improvement_direction as InsightImprovementDirection) ??
      InsightImprovementDirection.DECREASE,
  );

  // Agent template state – empty string means "All agents"
  const [selectedAgentTemplate, setSelectedAgentTemplate] = useState<string>(
    defaultValues?.agent_template_id ?? '',
  );
  const [agentTemplates, setAgentTemplates] = useState<AgentTemplate[]>([]);
  const [isAgentSelectOpen, setIsAgentSelectOpen] = useState(false);

  // ----------------------------------------------------------------------
  // Load agent templates
  // ----------------------------------------------------------------------
  useEffect(() => {
    if (open && accessToken) {
      getAllAgentTemplates(accessToken, {
        page: 1,
        items_per_page: 1000, // Get all templates
        keywords: [],
        sort_by: SortBy.NAME,
        sort_order: SortOrder.ASC,
        team_id: activeTeamId,
      })
        .then((response: { agent_templates: AgentTemplate[] }) => {
          const templates = response.agent_templates || [];
          setAgentTemplates(templates);
        })
        .catch((error: Error) => {
          console.error('Failed to load agent templates:', error);
          toast.error('Failed to load agent templates');
        });
    }
  }, [open, accessToken, activeTeamId]);

  // ----------------------------------------------------------------------
  // Reset form when modal toggles open/close
  // ----------------------------------------------------------------------
  useEffect(() => {
    if (open) {
      // On open, if in edit mode use defaultValues else clear
      if (mode === 'edit' && defaultValues) {
        setName(defaultValues.name ?? '');
        setDescription(defaultValues.description ?? '');
        // ticket medium remains unchanged (taken from defaultValues when editing)
        setSampleSize(defaultValues.sample_size ?? 3000);
        setRunPeriod((defaultValues.run_period as RunPeriod) ?? RunPeriod.DAILY);
        const cfg = defaultValues.ticket_filter_config;
        setInsightType(cfg?.type ?? InsightType.STATIC);
        setElasticFilterRaw(JSON.stringify(cfg?.elastic_filter ?? {}, null, 0));
        setLlmFilterPrompt(cfg?.type === InsightType.DYNAMIC ? cfg.llm_based_filter : '');
        setWhatUserWants(
          defaultValues.what_does_user_want_to_know ?? defaultValues.objective ?? '',
        );
        setClusterEnabled(defaultValues.cluster_config?.enabled ?? true);
        setImprovementDirection(
          defaultValues.improvement_direction ?? InsightImprovementDirection.DECREASE,
        );

        // Use the dedicated agent_template_id field ("" denotes All agents)
        setSelectedAgentTemplate(defaultValues.agent_template_id ?? '');
      } else {
        // create – reset to defaults
        setName('');
        setDescription('');
        // ticket medium comes from global filter in create mode
        setSampleSize(3000);
        setRunPeriod(RunPeriod.DAILY);
        setInsightType(InsightType.STATIC);
        setElasticFilterRaw('{}');
        setLlmFilterPrompt('');
        setWhatUserWants('');
        setClusterEnabled(true);
        setImprovementDirection(InsightImprovementDirection.DECREASE);
        setSelectedAgentTemplate(''); // Default to All agents
      }
      setFilterError(null);
      setClarifyQuestion(null);
      setClarifyAttempts(0);
      setSubmitting(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  // Autofocus textarea when clarification required
  useEffect(() => {
    if (clarifyQuestion) {
      const el = document.getElementById('what-user-wants-textarea');
      if (el) el.focus();
    }
  }, [clarifyQuestion]);

  // ----------------------------------------------------------------------
  // Submit handler
  // ----------------------------------------------------------------------
  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!accessToken) return;

    // Build ticket_filter_config
    let ticket_filter_config: TicketFilterConfig;
    if (insightType === InsightType.STATIC) {
      try {
        const parsed = JSON.parse(elasticFilterRaw || '{}');
        ticket_filter_config = {
          type: InsightType.STATIC,
          elastic_filter: parsed,
        };
        setFilterError(null);
      } catch {
        setFilterError('Invalid JSON for elastic filter');
        return;
      }
    } else {
      let elasticObj = {};
      try {
        elasticObj = JSON.parse(elasticFilterRaw || '{}');
        setFilterError(null);
      } catch {
        setFilterError('Invalid JSON for elastic filter');
        return;
      }

      ticket_filter_config = {
        type: InsightType.DYNAMIC,
        elastic_filter: elasticObj,
        llm_based_filter: llmFilterPrompt,
      };
    }

    const basePayload: Partial<CreateInsightPayload> = {
      org_id: orgId,
      name,
      description,
      ticket_filter_config,
      cluster_config: { enabled: clusterEnabled },
      ticket_medium: ticketMedium,
      sample_size: sampleSize,
      run_period: runPeriod,
      is_active: true,
      what_does_user_want_to_know: clusterEnabled ? whatUserWants : '',
      agent_template_id: selectedAgentTemplate,
      improvement_direction: improvementDirection,
    };

    const MAX_CLARIFY_RETRIES = 5;
    if (clarifyAttempts >= MAX_CLARIFY_RETRIES) {
      toast.error('Maximum clarification attempts exceeded. Please try again later.');
      return;
    }

    setSubmitting(true);

    try {
      if (mode === 'edit' && !insightId) {
        toast.error('Missing insight ID for update');
        setSubmitting(false);
        return;
      }

      const res =
        mode === 'create'
          ? await createInsight(accessToken, {
              ...basePayload,
              team_id: activeTeamId,
            } as CreateInsightPayload)
          : await updateInsight(accessToken, insightId!, basePayload, activeTeamId);

      if (isClarifyResponse(res)) {
        // Need more info – show question and keep modal open.
        setClarifyQuestion(res.question_to_ask_user ?? 'Please clarify');
        setClarifyAttempts((prev) => prev + 1);
        setSubmitting(false);
        return;
      }

      // Success
      setClarifyQuestion(null);
      setClarifyAttempts(0);
      setSubmitting(false);
      onSuccess();
      onOpenChange(false);
      toast.success(mode === 'create' ? 'Insight created' : 'Insight updated');
    } catch (err: any) {
      setSubmitting(false);
      toast.error(err.message ?? 'Failed to submit insight');
    }
  };

  const dialogTitle = mode === 'create' ? 'Create Insight' : 'Edit Insight';
  const submitLabel = submitting
    ? mode === 'create'
      ? 'Creating...'
      : 'Updating...'
    : mode === 'create'
      ? 'Create Insight'
      : 'Save';

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-[700px] h-[90vh] flex flex-col p-0">
        <div className="p-6 flex-shrink-0 border-b">
          <DialogTitle>
            {'Create '}
            <span className="col-span-3">{ticketMedium}</span>
            {' insight'}
          </DialogTitle>
        </div>
        {clarifyQuestion && (
          <div className="px-6 flex-shrink-0">
            <Alert className="mb-4 bg-yellow-100 text-yellow-800">{clarifyQuestion}</Alert>
          </div>
        )}
        <form onSubmit={handleSubmit} className="flex-1 flex flex-col min-h-0">
          <div className="flex-1 overflow-y-auto px-6 space-y-4">
            <div className="space-y-6">
              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-2">
                  <label htmlFor="insight-name" className="text-sm font-medium">
                    Name
                  </label>
                  <Input
                    id="insight-name"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    required
                  />
                </div>
                <div className="space-y-2">
                  <label htmlFor="insight-description" className="text-sm font-medium">
                    Description
                  </label>
                  <Input
                    id="insight-description"
                    value={description}
                    onChange={(e) => setDescription(e.target.value)}
                    required
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-2">
                  <label className="text-sm font-medium">Agent template</label>
                  <Popover open={isAgentSelectOpen} onOpenChange={setIsAgentSelectOpen}>
                    <PopoverTrigger asChild>
                      <Button
                        type="button"
                        variant="outline"
                        role="combobox"
                        aria-expanded={isAgentSelectOpen}
                        className="w-full justify-between bg-background-secondary"
                      >
                        {(() => {
                          const current = agentTemplates.find(
                            (t) => t.id === selectedAgentTemplate,
                          );
                          return current ? current.name : 'All agents';
                        })()}
                        <ChevronsUpDown className="ml-2 h-4 w-4 shrink-0 opacity-50" />
                      </Button>
                    </PopoverTrigger>
                    <PopoverContent className="w-[var(--radix-popover-trigger-width)] p-0 bg-background border shadow-md">
                      <Command>
                        <CommandInput placeholder="Search agents..." />
                        <CommandEmpty>No agents found.</CommandEmpty>
                        <CommandGroup>
                          <ScrollArea className="max-h-64">
                            <CommandItem
                              key="all"
                              value="All agents"
                              className="pl-2"
                              onSelect={() => {
                                setSelectedAgentTemplate('');
                                setIsAgentSelectOpen(false);
                              }}
                            >
                              <Check
                                className={cn(
                                  'mr-2 h-4 w-4',
                                  selectedAgentTemplate === '' ? 'opacity-100' : 'opacity-0',
                                )}
                              />
                              All agents
                            </CommandItem>
                            {agentTemplates.map((template) => (
                              <CommandItem
                                key={template.id}
                                value={template.name}
                                className="pl-2"
                                onSelect={() => {
                                  setSelectedAgentTemplate(template.id);
                                  setIsAgentSelectOpen(false);
                                }}
                              >
                                <Check
                                  className={cn(
                                    'mr-2 h-4 w-4',
                                    selectedAgentTemplate === template.id
                                      ? 'opacity-100'
                                      : 'opacity-0',
                                  )}
                                />
                                {template.name}
                              </CommandItem>
                            ))}
                          </ScrollArea>
                        </CommandGroup>
                      </Command>
                    </PopoverContent>
                  </Popover>
                </div>
                <div className="space-y-2">
                  <label htmlFor="improvement-direction-select" className="text-sm font-medium">
                    Improvement direction
                  </label>
                  <Select
                    value={improvementDirection}
                    onValueChange={(val) =>
                      setImprovementDirection(val as InsightImprovementDirection)
                    }
                  >
                    <SelectTrigger
                      id="improvement-direction-select"
                      className="bg-background-secondary"
                    >
                      <SelectValue placeholder="Select direction" />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value={InsightImprovementDirection.DECREASE}>
                        Decrease (lower rate is better)
                      </SelectItem>
                      <SelectItem value={InsightImprovementDirection.INCREASE}>
                        Increase (higher rate is better)
                      </SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              </div>
              <div className="grid grid-cols-3 gap-4">
                <div className="space-y-2">
                  <label htmlFor="run-period-select" className="text-sm font-medium">
                    Run period
                  </label>
                  <Select value={runPeriod} onValueChange={(val) => setRunPeriod(val as RunPeriod)}>
                    <SelectTrigger id="run-period-select" className="bg-background-secondary">
                      <SelectValue placeholder="Select period" />
                    </SelectTrigger>
                    <SelectContent>
                      {Object.values(RunPeriod).map((period) => (
                        <SelectItem key={period} value={period}>
                          {period.charAt(0).toUpperCase() + period.slice(1)}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-2">
                  <label htmlFor="sample-size" className="text-sm font-medium">
                    Sample size
                  </label>
                  <Input
                    id="sample-size"
                    type="number"
                    min={100}
                    max={5000}
                    value={sampleSize}
                    onChange={(e) => setSampleSize(Number(e.target.value))}
                    required
                  />
                </div>
                <div className="space-y-2">
                  <label htmlFor="insight-type-select" className="text-sm font-medium">
                    Type
                  </label>
                  <Select
                    value={insightType}
                    onValueChange={(val) => setInsightType(val as InsightType)}
                  >
                    <SelectTrigger id="insight-type-select" className="bg-background-secondary">
                      <SelectValue placeholder="Select type" />
                    </SelectTrigger>
                    <SelectContent>
                      {Object.values(InsightType).map((t) => (
                        <SelectItem key={t} value={t}>
                          {t.charAt(0).toUpperCase() + t.slice(1)}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
              </div>
              {insightType === InsightType.STATIC && (
                <div className="space-y-2">
                  <label htmlFor="elastic-filter" className="text-sm font-medium">
                    Elastic filter (JSON)
                  </label>
                  <textarea
                    id="elastic-filter"
                    value={elasticFilterRaw}
                    onChange={(e) => setElasticFilterRaw(e.target.value)}
                    className="h-24 w-full p-2 border rounded-md font-mono text-sm bg-background-secondary"
                  />
                  {filterError && <p className="text-red-500 text-sm">{filterError}</p>}
                </div>
              )}

              {insightType === InsightType.DYNAMIC && (
                <>
                  <div className="space-y-2">
                    <label htmlFor="elastic-filter" className="text-sm font-medium">
                      (Optional) Elastic filter JSON
                    </label>
                    <textarea
                      id="elastic-filter"
                      value={elasticFilterRaw}
                      onChange={(e) => setElasticFilterRaw(e.target.value)}
                      className="h-20 w-full p-2 border rounded-md font-mono text-sm bg-background-secondary"
                      placeholder="{}"
                    />
                  </div>
                  {filterError && <p className="text-red-500 text-sm">{filterError}</p>}

                  <div className="space-y-2">
                    <label htmlFor="llm-filter" className="text-sm font-medium">
                      LLM filter prompt
                    </label>
                    <textarea
                      id="llm-filter"
                      value={llmFilterPrompt}
                      onChange={(e) => setLlmFilterPrompt(e.target.value)}
                      className="h-24 w-full p-2 border rounded-md text-sm bg-background-secondary"
                      placeholder="Describe how to filter tickets using LLM..."
                      required
                    />
                  </div>
                </>
              )}
              {clusterEnabled && (
                <div className="space-y-2">
                  <label htmlFor="what-user-wants-textarea" className="text-sm font-medium">
                    What do you want to know from the Insight?
                  </label>
                  <textarea
                    id="what-user-wants-textarea"
                    value={whatUserWants}
                    onChange={(e) => {
                      setWhatUserWants(e.target.value);
                      if (clarifyQuestion) setClarifyQuestion(null);
                    }}
                    className="h-20 w-full p-2 border rounded-md text-sm resize-y bg-background-secondary"
                    required={clusterEnabled}
                  />
                </div>
              )}

              {isUserInGiga && (
                <div className="grid grid-cols-2 gap-4">
                  <div className="space-y-2">
                    <label htmlFor="cluster-toggle" className="text-sm font-medium">
                      Run clustering (Visible to Giga only)
                    </label>
                    <div className="pt-2">
                      <Switch
                        id="cluster-toggle"
                        checked={clusterEnabled}
                        onCheckedChange={setClusterEnabled}
                      />
                    </div>
                  </div>
                </div>
              )}
            </div>
          </div>

          <div className="flex justify-end gap-3 p-6 border-t flex-shrink-0">
            <Button
              type="button"
              variant="outline"
              onClick={() => onOpenChange(false)}
              disabled={submitting}
              size={'sm'}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={submitting || !name} size="sm">
              {submitLabel}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
};
