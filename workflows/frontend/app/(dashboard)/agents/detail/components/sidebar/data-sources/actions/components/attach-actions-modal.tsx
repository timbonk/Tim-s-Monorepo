'use client';

import { listTemplatesForAttach } from '@/app/(dashboard)/actions/actions';
import {
  AuthHeader,
  LLMAction,
  LLMActionTemplateAttachSummary,
} from '@/app/(dashboard)/actions/types';
import { RootState } from '@/app/state';
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Checkbox } from '@/components/ui/checkbox';
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import { ScrollArea } from '@/components/ui/scroll-area';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { cn } from '@/lib/utils';
import { useAtom, useAtomValue } from 'jotai';
import {
  AlertCircle,
  Info,
  Pencil,
  Plus,
  Search,
  Zap,
  ZapOff,
  Brain,
  ArrowRight,
} from 'lucide-react';
import * as React from 'react';
import { useSelector } from 'react-redux';
import { Agent } from '@/app/(dashboard)/agents/types';
import { ACTIONS_API_ROUTE, AGENTS_API_ROUTE } from '@/constants/apis.ts/internal-routes/routes';
import { AGENTS_RUN_ACTION } from '@/constants/apis.ts/internal-routes/agents';
import { selectedAgentAtom } from '@/jotai/agents';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { useRouter } from 'next/navigation';
import { APP_ROUTES } from '@/app/routes';
import { EmptyCard } from '@/app/components/cards/emptyCard';
import { BodySmall } from '@/components/typography/brand';
import useIsMemberRole from '@/hooks/auth/useIsMemberRole';
import { useIsAgentLocked } from '@/app/(dashboard)/agents/hooks/useIsAgentLocked';

// Convert a template summary into the LLMAction shape for agent attachment.
// headers is filler to satisfy the LLMAction type — not displayed or saved.
const templateToAttachableAction = (template: LLMActionTemplateAttachSummary): LLMAction | null => {
  const summary = template.latest_version_summary;
  if (!summary) return null;
  return {
    id: summary.id,
    template: template.id,
    name: template.name,
    description: template.description,
    method: summary.method,
    url: summary.url,
    headers: [],
    team_id: template.team_id,
    team: template.team_id,
    created_at: template.created_at,
    updated_at: template.updated_at,
    status: 'LIVE',
    is_available_to_llm: true,
  };
};

// Match two actions by template ID (stable across renames and republishes).
// Falls back to name for reasoning agents and legacy rows without template.
const isSameAction = (a: LLMAction | Agent, b: LLMAction | Agent): boolean => {
  const aTemplate = 'template' in a ? (a as LLMAction).template : undefined;
  const bTemplate = 'template' in b ? (b as LLMAction).template : undefined;
  if (aTemplate && bTemplate) return aTemplate === bTemplate;
  return a.name === b.name;
};

// Utility Functions
const getMethodStyles = (method: string) => {
  const styles: Record<string, string> = {
    GET: 'bg-blue-950 text-blue-400 border-blue-500/50',
    POST: 'bg-green-950 text-green-400 border-green-500/50',
    DELETE: 'bg-red-950 text-red-400 border-red-500/50',
    PUT: 'bg-brand-950 text-brand-400 border-brand-500/50',
  };
  return (
    styles[method.toUpperCase()] ||
    'bg-background-secondary dark:bg-neutral-800 text-secondary dark:text-neutral-400'
  );
};

// Reusable Components
const MethodBadge = ({ method }: { method: string }) => {
  return (
    <Badge variant="outline" className={cn('border-border', getMethodStyles(method))}>
      {method}
    </Badge>
  );
};

const InfoTooltip = ({ content }: { content: string }) => {
  return (
    <TooltipProvider>
      <Tooltip>
        <TooltipTrigger>
          <Info className="h-4 w-4" />
        </TooltipTrigger>
        <TooltipContent className="py-1 px-2 max-w-[300px]">
          <BodySmall>{content}</BodySmall>
        </TooltipContent>
      </Tooltip>
    </TooltipProvider>
  );
};

const AvailabilityAlert = () => {
  const router = useRouter();
  const isMember = useIsMemberRole();

  async function handleClick() {
    router.push(APP_ROUTES.ACTIONS.ROOT);
  }

  return (
    <Alert
      variant="default"
      className="space-y-2 mt-0 pt-2 bg-brand-500/5 border-brand-500/50 text-brand-400"
    >
      <AlertCircle className="h-4 w-4" />
      <AlertTitle>API availability</AlertTitle>
      <AlertDescription>
        Some APIs have not been published yet and cannot be selected. Published APIs are ready to
        use and can be added to your agent.
      </AlertDescription>
      <Button variant="ghost" onClick={handleClick} disabled={isMember}>
        <span>Create an API</span>
        <ArrowRight className="h-4 w-4" />
      </Button>
    </Alert>
  );
};

const SearchInput = ({ value, onChange }: { value: string; onChange: (value: string) => void }) => {
  return (
    <div className="relative">
      <Search className="absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
      <Input
        placeholder="Search APIs..."
        className="pl-9 bg-background-secondary dark:bg-neutral-900 border-border"
        value={value}
        onChange={(e) => onChange(e.target.value)}
      />
    </div>
  );
};

interface ActionTableRowProps {
  action: LLMAction;
  isSelected?: boolean;
  onSelect?: (checked: boolean) => void;
  updateActionAvailability?: (id: string, value: boolean) => void;
  disabled?: boolean;
}

const ActionTableRow = ({
  action,
  isSelected,
  onSelect,
  updateActionAvailability,
  disabled,
}: ActionTableRowProps) => {
  const isReasoningAgent = action.url?.includes('/api/agents/');
  const method = 'method' in action ? action.method : 'POST';

  return (
    <TableRow key={action.id} className={disabled ? 'opacity-50' : undefined}>
      <TableCell className="w-[50px]">
        <Checkbox checked={isSelected} onCheckedChange={onSelect} disabled={disabled} />
      </TableCell>
      <TableCell className="font-medium w-[200px]">{action.name}</TableCell>
      <TableCell className="text-secondary dark:text-neutral-400">{action.description}</TableCell>
      <TableCell className="w-[100px] text-left">
        <MethodBadge method={method} />
      </TableCell>
      {!isReasoningAgent && (
        <TableCell className="w-[100px] text-left">
          <Select
            value={action.is_available_to_llm ? 'available' : 'restricted'}
            onValueChange={(value) => updateActionAvailability?.(action.id, value === 'available')}
            disabled={disabled || !isSelected}
          >
            <SelectTrigger
              id="llm-availability"
              className="w-full border-0 p-0 shadow-none bg-transparent focus:ring-0 mr-2"
            >
              <SelectValue placeholder="Select availability">
                <div className="flex items-center gap-2">
                  <Badge
                    variant="secondary"
                    className={
                      action.is_available_to_llm
                        ? 'bg-green-700/50 text-green-400'
                        : 'bg-background-secondary dark:bg-neutral-700/50 text-secondary'
                    }
                  >
                    {action.is_available_to_llm ? 'LLM Available' : 'Via Codeblock'}
                  </Badge>
                </div>
              </SelectValue>
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="available">
                <div className="flex items-center gap-2 border-none">
                  <Badge variant="secondary" className="bg-green-700/50 text-green-400">
                    LLM Available
                  </Badge>
                </div>
              </SelectItem>
              <SelectItem value="restricted">
                <div className="flex items-center gap-2">
                  <Badge
                    variant="secondary"
                    className="bg-background-secondary dark:bg-neutral-700/50 text-secondary"
                  >
                    Via Codeblock
                  </Badge>
                </div>
              </SelectItem>
            </SelectContent>
          </Select>
        </TableCell>
      )}
    </TableRow>
  );
};

const ActionsSectionHeader = ({
  icon: Icon,
  title,
  showTooltip,
}: {
  icon: any;
  title: string;
  showTooltip?: boolean;
}) => {
  return (
    <div className="p-4 border-b border-border">
      <div className="flex items-center gap-2 text-sm font-medium">
        <Icon className="h-4 w-4 text-brand-400" />
        <span className="text-secondary dark:text-neutral-400">{title}</span>
        {showTooltip && (
          <InfoTooltip content="APIs must be published before they can be attached to an agent" />
        )}
      </div>
    </div>
  );
};

interface ActionsTableProps {
  actions: LLMAction[];
  selectedActions?: LLMAction[];
  onSelect?: (action: LLMAction, checked: boolean) => void;
  updateActionAvailability?: (id: string, value: boolean) => void;
  disabled?: boolean;
  showHeader?: boolean;
}

const ActionsTable = ({
  actions,
  selectedActions,
  onSelect,
  updateActionAvailability,
  disabled,
  showHeader = true,
}: ActionsTableProps) => {
  const isReasoningAgent = actions.some((action) => action.url?.includes('/api/agents/'));
  function isSelected(action: LLMAction | Agent) {
    return selectedActions?.some((a) => isSameAction(a, action));
  }

  return (
    <Table>
      {showHeader && (
        <TableHeader>
          <TableRow>
            <TableHead className="w-[50px]"></TableHead>
            <TableHead className="w-[200px]">Name</TableHead>
            <TableHead className="flex-1">Description</TableHead>
            <TableHead className="w-[100px] text-left">Method</TableHead>
            {!isReasoningAgent && (
              <TableHead className="w-[100px] text-left">Availability</TableHead>
            )}
          </TableRow>
        </TableHeader>
      )}
      <TableBody>
        {actions.map((action) => (
          <ActionTableRow
            key={action.id}
            action={action}
            isSelected={isSelected(action)}
            onSelect={onSelect ? (checked) => onSelect(action as LLMAction, checked) : undefined}
            updateActionAvailability={updateActionAvailability}
            disabled={disabled}
          />
        ))}
      </TableBody>
    </Table>
  );
};

interface ReasoningActionsTableProps {
  actions: LLMAction[];
  selectedActions?: LLMAction[];
  onSelect?: (agent: Agent, checked: boolean) => void; // Different type for reasoning agents
  disabled?: boolean;
  showHeader?: boolean;
}

const ReasoningActionsTable = (props: ReasoningActionsTableProps) => {
  return <ActionsTable {...props} onSelect={props.onSelect as any} />;
};

// Add this new type after the imports
type TabType = 'APIs' | 'reasoning';

// Add this new component before AttachActionsModal
const TabButton = ({
  active,
  onClick,
  children,
}: {
  active: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) => {
  return (
    <Button
      variant="ghost"
      onClick={onClick}
      className={cn(
        'flex items-center gap-2',
        active ? 'bg-brand-500/10 text-brand-400' : 'text-secondary dark:text-neutral-400',
      )}
    >
      {children}
    </Button>
  );
};

export const AttachActionsModal = () => {
  const router = useRouter();
  const isMember = useIsMemberRole();

  async function handleGoToActions() {
    await router.push(APP_ROUTES.ACTIONS.ROOT);
  }

  const accessToken = useAtomValue(activeOrgTokenAtom);
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const isAgentDisabled = useIsAgentLocked(selectedAgent);

  const reasoningAgents = useSelector(
    (state: RootState) => state.agents.reasoning_agents_available,
  );

  if (!selectedAgent) {
    throw new Error('No selected agent');
  }

  const [searchQuery, setSearchQuery] = React.useState('');
  const [allTemplates, setAllTemplates] = React.useState<LLMActionTemplateAttachSummary[]>([]);
  const [selectedActions, setSelectedActions] = React.useState<LLMAction[]>([
    ...selectedAgent.actions,
    ...(selectedAgent.reasoning_actions || []).map((agent) => ({
      id: agent.id,
      name: agent.name,
      description: agent.description || '',
      is_available_to_llm: false,
      method: 'POST' as const,
      status: 'LIVE' as const,
      url: `/api/${AGENTS_API_ROUTE}/${agent.id}/${AGENTS_RUN_ACTION}`,
      headers: [] as AuthHeader[],
      created_at: Date.now(),
      updated_at: Date.now(),
    })),
  ]);

  const closeRef = React.useRef<HTMLButtonElement>(null);

  const [activeTab, setActiveTab] = React.useState<TabType>('APIs');

  const [selectedReasoningAgents, setSelectedReasoningAgents] = React.useState<Agent[]>(
    selectedAgent.reasoning_actions || [],
  );

  React.useEffect(() => {
    async function getTemplates() {
      const teamId = selectedAgent?.agent_template?.team;
      const templates = await listTemplatesForAttach(accessToken as string, teamId);
      setAllTemplates(templates);

      // Reconcile selectedActions to use latest published version IDs and
      // backfill template IDs on legacy rows that only have name.
      setSelectedActions((prev) =>
        prev.map((action) => {
          const tpl = action.template
            ? templates.find((t) => t.id === action.template)
            : templates.find((t) => t.name === action.name);
          if (tpl?.latest_version_summary) {
            return { ...action, id: tpl.latest_version_summary.id, template: tpl.id };
          }
          return action;
        }),
      );
    }

    getTemplates();
  }, [accessToken, selectedAgent?.agent_template]);

  if (!allTemplates) return null;

  // Convert templates to LLMAction shapes for the table
  // Published templates -> selectable live actions
  // Unpublished templates -> disabled draft actions
  const publishedActions: LLMAction[] = allTemplates
    .filter((t) => t.versions_count > 0)
    .map((t) => templateToAttachableAction(t))
    .filter((a): a is LLMAction => a !== null);

  // Draft-only rows are shown disabled in the table. url and headers are
  // filler to satisfy the LLMAction type — they are not displayed or saved.
  const draftOnlyActions: LLMAction[] = allTemplates
    .filter((t) => t.versions_count === 0)
    .map((t) => ({
      id: t.id,
      name: t.name,
      description: t.description,
      method: (t.draft_method ?? 'GET') as LLMAction['method'],
      url: '',
      headers: [],
      team_id: t.team_id,
      team: t.team_id,
      created_at: t.created_at,
      updated_at: t.updated_at,
      status: 'DRAFT' as const,
      is_available_to_llm: false,
    }));

  // Enrich published actions with the is_available_to_llm value from
  // selectedActions (which is initialised from selectedAgent.actions and
  // updated by the user via the availability dropdown).
  const enrichedPublished = publishedActions.map((action) => {
    const existing = selectedActions.find((a) => isSameAction(a, action));
    return existing ? { ...action, is_available_to_llm: existing.is_available_to_llm } : action;
  });

  const filteredPublished = enrichedPublished.filter(
    (action) =>
      action.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      action.description?.toLowerCase().includes(searchQuery.toLowerCase()),
  );

  const filteredDrafts = draftOnlyActions.filter(
    (action) =>
      action.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      action.description?.toLowerCase().includes(searchQuery.toLowerCase()),
  );

  const filteredReasoningAgents = reasoningAgents
    .filter(
      (agent) =>
        agent.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
        agent.description?.toLowerCase().includes(searchQuery.toLowerCase()),
    )
    .map((agent) => ({
      id: agent.latest_version,
      name: agent.name,
      description: agent.description || '',
      method: 'POST' as const,
      status: 'LIVE' as const,
      url: `/api/${AGENTS_API_ROUTE}/${agent.id}/${AGENTS_RUN_ACTION}`,
      is_available_to_llm: false,
      headers: [] as AuthHeader[],
      created_at: Date.now(),
      updated_at: Date.now(),
      is_public: false,
    })) as LLMAction[];

  const allPublished = allTemplates.every((t) => t.versions_count > 0);

  function handleActionSelect(action: LLMAction | Agent, checked: boolean) {
    // Match by template ID to avoid duplicates across renames/republishes.
    setSelectedActions(
      checked
        ? [...selectedActions.filter((a) => !isSameAction(a, action)), action as LLMAction]
        : selectedActions.filter((a) => !isSameAction(a, action)),
    );
  }

  function updateActionAvailability(id: string, value: boolean) {
    // Update the selectedActions array if the action is selected
    setSelectedActions((prevSelected) =>
      prevSelected.map((action) =>
        action.id === id ? { ...action, is_available_to_llm: value } : action,
      ),
    );
  }

  function handleReasoningAgentSelect(agent: Agent, checked: boolean) {
    setSelectedReasoningAgents(
      checked
        ? [...selectedReasoningAgents, agent]
        : selectedReasoningAgents.filter((a) => a.id !== agent.id),
    );
  }

  function handleAddSelected() {
    // Filter out reasoning agents from regular actions
    const regularActions = selectedActions.filter(
      (action) => !action.url?.includes(`/api/${AGENTS_API_ROUTE}/`), // Only keep non-agent actions
    );

    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        actions: regularActions,
        reasoning_actions: selectedReasoningAgents as unknown as Agent[],
      };
    });

    closeRef.current?.click();
  }

  return (
    <Dialog>
      <DialogTrigger asChild>
        <Button className="border-border hover:border-border" size="sm" disabled={isAgentDisabled}>
          {selectedAgent.actions.length === 0 ? (
            <>
              <Plus className="h-4 w-4" />
              <span>Add new API</span>
            </>
          ) : (
            <>
              <Pencil className="h-4 w-4 mr-2" />
              <span>Manage APIs</span>
            </>
          )}
        </Button>
      </DialogTrigger>
      <DialogContent className="sm:max-w-[800px] bg-background-secondary dark:bg-neutral-900 border-border overflow-hidden flex flex-col max-h-[90vh]">
        <DialogHeader>
          <DialogTitle>Add APIs</DialogTitle>
          <DialogDescription className="text-secondary dark:text-neutral-400">
            Select APIs to add to your agent's capabilities. Only published APIs can be selected.
          </DialogDescription>
        </DialogHeader>

        {!allPublished && <AvailabilityAlert />}

        <SearchInput value={searchQuery} onChange={setSearchQuery} />

        <ScrollArea className="h-[400px] rounded-md border border-border">
          <div className="flex gap-2 py-2 border-b border-border">
            <TabButton active={activeTab === 'APIs'} onClick={() => setActiveTab('APIs')}>
              <Zap className="h-4 w-4" />
              Published APIs
            </TabButton>
            <TabButton active={activeTab === 'reasoning'} onClick={() => setActiveTab('reasoning')}>
              <Brain className="h-4 w-4" />
              Reasoning Agents
            </TabButton>
          </div>

          {activeTab === 'APIs' ? (
            <>
              {filteredPublished.length > 0 && (
                <ActionsTable
                  actions={filteredPublished}
                  selectedActions={selectedActions}
                  updateActionAvailability={updateActionAvailability}
                  onSelect={handleActionSelect}
                />
              )}

              {filteredDrafts.length > 0 && (
                <>
                  <ActionsSectionHeader icon={ZapOff} title="Unpublished APIs" showTooltip />
                  <ActionsTable actions={filteredDrafts} disabled showHeader={false} />
                </>
              )}

              {[...filteredPublished, ...filteredDrafts].length === 0 && (
                <EmptyCard
                  header={'No APIs yet'}
                  description={
                    'Create your first API to enable your agent to interact with public and private endpoints'
                  }
                  icon={Zap}
                  buttons={[
                    {
                      label: 'Create an API',
                      onClick: handleGoToActions,
                      disabled: isAgentDisabled || isMember,
                    },
                  ]}
                />
              )}
            </>
          ) : (
            <ReasoningActionsTable
              actions={filteredReasoningAgents}
              selectedActions={selectedReasoningAgents.map((agent) => ({
                id: agent.id,
                name: agent.name,
                description: agent.description || '',
                method: 'POST' as const,
                status: 'LIVE' as const,
                url: `/api/${AGENTS_API_ROUTE}/${agent.id}/${AGENTS_RUN_ACTION}`,
                is_available_to_llm: false,
                headers: [] as AuthHeader[],
                created_at: Date.now(),
                updated_at: Date.now(),
              }))}
              onSelect={handleReasoningAgentSelect}
            />
          )}
        </ScrollArea>

        {[...filteredPublished, ...filteredDrafts].length > 0 && (
          <div className="flex justify-end gap-3">
            <DialogClose asChild>
              <Button
                ref={closeRef}
                variant="outline"
                className="border-border hover:border-border"
              >
                Cancel
              </Button>
            </DialogClose>
            <Button onClick={handleAddSelected}>Add selected</Button>
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
};
