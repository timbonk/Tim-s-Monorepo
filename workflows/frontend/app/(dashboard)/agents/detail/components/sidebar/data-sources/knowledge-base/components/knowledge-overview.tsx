'use client';

import { AttachKnowledgeBaseModal } from './attach-knowledge-modal';
import { KnowledgeDetailsCard } from './knowledge-details-card';
import { pluralize } from '@/app/(dashboard)/agents/utils';
import { getAllKnowledgeBases } from '@/app/(dashboard)/knowledge/actions';
import { KnowledgeBase } from '@/app/(dashboard)/knowledge/types';
import { APP_ROUTES } from '@/app/routes';
import { RootState } from '@/app/state';
import { setKnowledgeBases } from '@/app/state/knowledgeBaseSlice';
import { formatNumber } from '@/app/utils/numbers';
import { TextContainer } from '@/components/containers/TextContainer';
import { Body, BodySmall, Heading5 } from '@/components/typography/brand';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '@/components/ui/collapsible';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { selectedAgentAtom } from '@/jotai/agents';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { cn } from '@/lib/utils';
import { useAtom, useAtomValue } from 'jotai';
import {
  Info,
  ChevronDown,
  ChevronRight,
  MoreVertical,
  MoreHorizontal,
  ExternalLink,
} from 'lucide-react';
import { useRouter } from 'next/navigation';
import { useEffect } from 'react';
import * as React from 'react';
import { useDispatch, useSelector } from 'react-redux';
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '@/components/ui/alert-dialog';
import { isDevModeAtom } from '@/jotai/agents';
import { SwitchText } from '@/components/ui/switch-text';
import { useIsAgentLocked } from '@/app/(dashboard)/agents/hooks/useIsAgentLocked';

// Add this new component before QuickStats
const TotalDocsSelector = () => {
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const totalDocs = selectedAgent?.rag_config.final_doc_count ?? 0;

  const handleChange = (value: string) => {
    if (!selectedAgent) return;
    const numValue = parseInt(value);
    if (isNaN(numValue)) return;

    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        rag_config: {
          ...prevState.rag_config,
          final_doc_count: numValue,
        },
      };
    });
  };

  return (
    <Select value={totalDocs.toString()} onValueChange={handleChange}>
      <SelectTrigger className="h-6 w-[70px] text-sm">
        <SelectValue placeholder="0" />
      </SelectTrigger>
      <SelectContent>
        {Array.from({ length: 11 }, (_, i) => (
          <SelectItem key={i} value={i.toString()}>
            {i}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
};

// Quick stats component
const QuickStats = () => {
  const selectedAgent = useAtomValue(selectedAgentAtom);
  const kbConfigs = selectedAgent?.rag_config.kb_configs;

  const selectedDocsCount = kbConfigs?.reduce((acc, kb) => acc + kb.num_docs, 0) || 0;
  const kbCount = kbConfigs?.length || 0;
  const totalDocs = selectedAgent?.rag_config.final_doc_count || 0;

  return (
    <Body className="flex flex-wrap items-center">
      <span className="inline-flex items-center flex-wrap">
        Your agent will get{' '}
        <span className="text-blue-400 font-medium bg-blue-400/10 px-1.5 py-0.5 rounded mx-1">
          {selectedDocsCount} {pluralize(selectedDocsCount, 'document', 'documents')}
        </span>{' '}
        from{' '}
        <span className="text-blue-400 font-medium bg-blue-400/10 px-1.5 py-0.5 rounded mx-1">
          {kbCount} {pluralize(kbCount, 'knowledge base', 'knowledge bases')}
        </span>{' '}
        and choose the{' '}
        <span className="inline-flex items-center mx-1">
          <TotalDocsSelector />
          <span className="ml-1">most relevant</span>
        </span>{' '}
        {pluralize(totalDocs, 'document', 'documents')} for each response.
      </span>
    </Body>
  );
};

// Contextual query toggle component (dev mode only)
const ContextualQueryToggle = () => {
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const isDevMode = useAtomValue(isDevModeAtom);
  const isAgentDisabled = useIsAgentLocked(selectedAgent);

  if (!isDevMode || !selectedAgent) return null;

  const contextualQuery = selectedAgent.rag_config.contextual_query ?? true;

  const handleContextualQueryChange = (value: boolean) => {
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        rag_config: {
          ...prevState.rag_config,
          contextual_query: value,
        },
      };
    });
  };

  return (
    <div className="space-y-4 mt-4">
      <div>
        <SwitchText
          id="contextual-query-enabled"
          checked={contextualQuery}
          onCheckedChange={handleContextualQueryChange}
          label="Contextual Query"
          disabled={isAgentDisabled}
        />
      </div>
      <BodySmall className="text-gray-500">
        When enabled, the agent will generate contextual queries based on conversation history to
        improve knowledge base retrieval.
      </BodySmall>
    </div>
  );
};

// Knowledge base list header component
const KnowledgeBaseListHeader = () => {
  return (
    <div className="flex justify-between items-center gap-2 mb-3">
      <div className="flex items-center gap-2">
        <span className="font-medium">Knowledge bases</span>
      </div>
      <AttachKnowledgeBaseModal />
    </div>
  );
};

// Individual knowledge base item component
const KnowledgeBaseItem = ({
  kb,
  index,
  isExpanded,
  onToggle,
  displayNumber,
}: {
  kb: KnowledgeBase;
  index: number;
  isExpanded: boolean;
  onToggle: () => void;
  displayNumber: number;
}) => {
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const router = useRouter();
  const isAgentDisabled = useIsAgentLocked(selectedAgent);

  const selectedKBConfig = selectedAgent?.rag_config.kb_configs.find((c) => c.kb_id === kb.id);
  const [showDetachConfirmation, setShowDetachConfirmation] = React.useState(false);

  function handleNavigateToKnowledgeBase(e: React.MouseEvent) {
    e.stopPropagation();
    window.open(APP_ROUTES.KNOWLEDGE.DETAIL(kb.id), '_blank');
  }

  function handleDetach() {
    if (!selectedAgent) return;

    const updatedKBConfigs = selectedAgent.rag_config.kb_configs.filter(
      (kbConfig) => kbConfig.kb_id !== kb.id,
    );

    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        rag_config: {
          ...prevState.rag_config,
          kb_configs: updatedKBConfigs,
        },
      };
    });
  }

  return (
    <Collapsible key={kb.id} open={isExpanded} onOpenChange={onToggle}>
      <div className="rounded-lg border border-border overflow-hidden">
        <CollapsibleTrigger className="w-full">
          <div
            className={cn(
              'flex items-center justify-between p-2',
              displayNumber === 1 ? 'bg-blue-400/10' : '',
            )}
          >
            <div className="flex items-center gap-4">
              <div
                className={cn(
                  'w-8 h-8 rounded-full flex items-center justify-center text-sm font-medium',
                  displayNumber === 1
                    ? 'bg-blue-400/20 text-blue-600 dark:text-blue-400'
                    : 'bg-background-secondary dark:bg-neutral-700/50 text-secondary dark:text-neutral-400',
                )}
              >
                {displayNumber}
              </div>
              <div className="space-y-2">
                <div>
                  <div className="text-start text-sm font-medium mb-1">{kb.name}</div>
                  <DocumentSelectionProgress
                    selected={selectedKBConfig?.num_docs || 0}
                    total={kb.documents.length}
                  />
                </div>
              </div>
            </div>
            <div className="flex items-center gap-3 min-w-[360px] justify-end">
              <div className="space-y-2">
                <div className="flex items-center gap-2 text-sm ">
                  <Badge
                    variant="secondary"
                    className="px-3 py-1 bg-background-secondary dark:bg-neutral-700/50 hover:bg-hover dark:hover:bg-neutral-700"
                  >
                    {formatNumber(kb.document_count)}{' '}
                    {pluralize(kb.documents.length, 'document', 'documents')}
                  </Badge>
                </div>
              </div>
              <Badge
                variant="secondary"
                className={cn(
                  'px-3 py-1',
                  displayNumber === 1
                    ? 'bg-blue-500/20 text-blue-600 dark:text-blue-400'
                    : 'bg-background-secondary dark:bg-neutral-700/50 text-secondary dark:text-neutral-300',
                )}
              >
                Priority {displayNumber}
              </Badge>
              <Button
                variant="ghost"
                size="icon"
                className="text-secondary dark:text-neutral-400 hover:text-primary dark:hover:text-neutral-200"
                onClick={handleNavigateToKnowledgeBase}
                title="View knowledge base"
              >
                <ExternalLink className="h-4 w-4" />
              </Button>
              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <Button
                    variant="ghost"
                    size="icon"
                    className="text-secondary"
                    disabled={isAgentDisabled}
                  >
                    <MoreHorizontal className="h-5 w-5" />
                  </Button>
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end">
                  <DropdownMenuItem onClick={handleNavigateToKnowledgeBase}>
                    View knowledge base
                  </DropdownMenuItem>
                  <DropdownMenuItem
                    className="text-red-500"
                    onClick={() => setShowDetachConfirmation(true)}
                  >
                    Detach
                  </DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
              {isExpanded ? (
                <ChevronDown className="h-5 w-5" />
              ) : (
                <ChevronRight className="h-5 w-5" />
              )}
            </div>
          </div>
        </CollapsibleTrigger>
        <CollapsibleContent>
          <div className="border-t border-border">
            <KnowledgeDetailsCard kb={kb} />
          </div>
        </CollapsibleContent>
      </div>

      <AlertDialog open={showDetachConfirmation} onOpenChange={setShowDetachConfirmation}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Detach Knowledge Base</AlertDialogTitle>
            <AlertDialogDescription>
              Are you sure you want to detach "{kb.name}" from this agent? This action can be undone
              by re-attaching the knowledge base later.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <AlertDialogAction
              onClick={() => {
                handleDetach();
                setShowDetachConfirmation(false);
              }}
              className="bg-red-500 hover:bg-red-600"
            >
              Detach
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </Collapsible>
  );
};

// Add this new component near the other component definitions
const EmptyKnowledgeBaseView = () => {
  return (
    <div className="flex flex-col items-center justify-center p-8 text-center space-y-3 bg-background-secondary dark:bg-neutral-800/30 rounded-lg border border-border">
      <Info className="h-8 w-8 text-secondary dark:text-neutral-400" />
      <div>
        <h3 className="font-medium mb-1">No knowledge bases attached</h3>
        <p className="text-sm text-secondary dark:text-neutral-400 mb-4">
          Attach knowledge bases to enable your agent to search through your documents.
        </p>
        <AttachKnowledgeBaseModal />
      </div>
    </div>
  );
};

// Add this new component
const DocumentSelectionProgress = ({ selected, total }: { selected: number; total: number }) => {
  const percentage = Math.round((selected / 10) * 100) || 0;

  return (
    <div className="flex justify-start items-center space-x-2 w-[200px]">
      <div className="flex justify-between min-w-fit text-xs text-secondary dark:text-neutral-400">
        <div>
          {selected} {pluralize(selected, 'document')} selected
        </div>
      </div>
      <div className="h-1.5 w-full bg-background-secondary dark:bg-neutral-700 rounded-full overflow-hidden">
        <div
          className="h-full bg-blue-400 rounded-full transition-all duration-300"
          style={{ width: `${percentage}%` }}
        />
      </div>
    </div>
  );
};

// Main component
export const KnowledgeOverview = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);

  const dispatch = useDispatch();
  const [isLoadingKBs, setIsLoadingKBs] = React.useState(false);
  const knowledgeBases = useSelector((state: RootState) => state.knowledge_base.knowledge_bases);
  const [expandedKB, setExpandedKB] = React.useState<string | null>(null);

  // Fetch knowledge bases for the agent's team from the backend
  useEffect(() => {
    if (!accessToken || !selectedAgent) return;

    async function fetchKnowledgeBases() {
      setIsLoadingKBs(true);
      try {
        const teamId = selectedAgent?.agent_template?.team ?? undefined;
        const data: KnowledgeBase[] = await getAllKnowledgeBases(accessToken as string, teamId);
        dispatch(setKnowledgeBases({ knowledgeBases: data }));
      } finally {
        setIsLoadingKBs(false);
      }
    }

    fetchKnowledgeBases();
  }, [accessToken, selectedAgent?.agent_template?.team, dispatch]);

  // Add a loading state instead of immediately redirecting
  if (!selectedAgent) {
    return <div className="p-4 text-center">Loading agent details...</div>;
  }

  // Filter knowledge bases to only include those in ragConfig.kb_configs
  const selectedKBs: KnowledgeBase[] = knowledgeBases.filter((kb) =>
    selectedAgent?.rag_config.kb_configs.some((config) => config.kb_id === kb.id),
  );

  // Sort knowledge bases based on priority from ragConfig
  const sortedKBs: (KnowledgeBase & { priority: number })[] = selectedKBs
    .map((kb) => ({
      ...kb,
      priority:
        selectedAgent?.rag_config.kb_configs.find((config) => config.kb_id === kb.id)?.priority ??
        0,
    }))
    .sort((a, b) => a.priority - b.priority);

  // Calculate display numbers (same number for same priority)
  const displayNumbers = sortedKBs.reduce<number[]>((acc, kb, index) => {
    if (index === 0) return [1];
    const prevKB = sortedKBs[index - 1];
    const displayNumber = kb.priority === prevKB.priority ? acc[index - 1] : acc[index - 1] + 1;
    return [...acc, displayNumber];
  }, []);

  const totalDocs = selectedAgent.rag_config.final_doc_count;

  function handleChange(value: number) {
    if (!selectedAgent) return;

    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        rag_config: {
          ...prevState.rag_config,
          final_doc_count: value,
        },
      };
    });
  }

  const showLoading = isLoadingKBs && sortedKBs.length === 0;
  return (
    <TextContainer variant="heading-5" isForm={true}>
      <Heading5 subheader={'Configure how your AI uses your knowledge bases'} isBorder={true}>
        Knowledge base overview
      </Heading5>
      <ContextualQueryToggle />
      {/* <QuickStats /> */}
      <div className="space-y-3">
        {showLoading && <div className="p-4 text-center">Loading knowledge bases...</div>}
        {!showLoading && sortedKBs.length > 0 && (
          <>
            <KnowledgeBaseListHeader />
            <div className="space-y-2">
              {sortedKBs.map((kb, index) => (
                <KnowledgeBaseItem
                  key={kb.id}
                  kb={kb}
                  index={index}
                  displayNumber={displayNumbers[index]}
                  isExpanded={expandedKB === kb.id}
                  onToggle={() => setExpandedKB(expandedKB === kb.id ? null : kb.id)}
                />
              ))}
            </div>
          </>
        )}
        {!showLoading && !sortedKBs.length && <EmptyKnowledgeBaseView />}
      </div>
    </TextContainer>
  );
};
