'use client';

import { getAllKnowledgeBases } from '@/app/(dashboard)/knowledge/actions';
import { KnowledgeBase } from '@/app/(dashboard)/knowledge/types';
import { KBConfig } from '@/app/(dashboard)/agents/types';
import { APP_ROUTES } from '@/app/routes';
import { RootState } from '@/app/state';
import { setKnowledgeBases } from '@/app/state/knowledgeBaseSlice';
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
import { AlertCircle, ArrowRight, FileText, Info, Plus, Search, ExternalLink } from 'lucide-react';
import { useRouter } from 'next/navigation';
import * as React from 'react';
import { useEffect } from 'react';
import { useSelector, useDispatch } from 'react-redux';
import { useAtom, useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { selectedAgentAtom } from '@/jotai/agents';
import { EmptyCard } from '@/app/components/cards/emptyCard';
import { useIsAgentLocked } from '@/app/(dashboard)/agents/hooks/useIsAgentLocked';

// Reusable Components
const SearchInput = ({ value, onChange }: { value: string; onChange: (value: string) => void }) => {
  return (
    <div className="relative">
      <Search className="absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
      <Input
        placeholder="Search knowledge bases..."
        className="pl-9 bg-background-secondary dark:bg-neutral-900 border-border"
        value={value}
        onChange={(e) => onChange(e.target.value)}
      />
    </div>
  );
};

const EmptyKBAlert = () => {
  const router = useRouter();
  const selectedAgent = useAtomValue(selectedAgentAtom);
  const isAgentDisabled = useIsAgentLocked(selectedAgent);

  function handleClick() {
    router.push(APP_ROUTES.KNOWLEDGE.ROOT);
  }

  return (
    <Alert
      variant="default"
      className="space-y-2 mt-0 pt-2 bg-brand-500/5 border-brand-500/50 text-brand-400"
    >
      <AlertCircle className="h-4 w-4" />
      <AlertTitle>Knowledge base availability</AlertTitle>
      <AlertDescription>
        Knowledge bases without documents cannot be attached. Add documents to make them available
        for use.
      </AlertDescription>
      <Button variant="ghost" onClick={handleClick} disabled={isAgentDisabled}>
        <span>Manage knowledge bases</span>
        <ArrowRight className="h-4 w-4" />
      </Button>
    </Alert>
  );
};

const KnowledgeBaseSectionHeader = ({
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
          <TooltipProvider>
            <Tooltip>
              <TooltipTrigger>
                <Info className="h-4 w-4" />
              </TooltipTrigger>
              <TooltipContent>
                <p>Add documents to these knowledge bases to make them available</p>
              </TooltipContent>
            </Tooltip>
          </TooltipProvider>
        )}
      </div>
    </div>
  );
};

interface KBTableRowProps {
  kb: KnowledgeBase;
  isSelected?: boolean;
  onSelect?: (checked: boolean) => void;
  disabled?: boolean;
}

const KBTableRow = ({ kb, isSelected, onSelect, disabled }: KBTableRowProps) => {
  const router = useRouter();

  function handleNavigateToKnowledgeBase(e: React.MouseEvent) {
    e.stopPropagation();
    window.open(APP_ROUTES.KNOWLEDGE.DETAIL(kb.id), '_blank');
  }

  return (
    <TableRow key={kb.id} className={disabled ? 'opacity-50' : undefined}>
      <TableCell className="w-[28px] pr-1 align-middle">
        <div className="flex items-center justify-center w-4 h-4">
          <Checkbox checked={isSelected} onCheckedChange={onSelect} disabled={disabled} />
        </div>
      </TableCell>
      <TableCell className="font-medium align-middle pl-1">{kb.name}</TableCell>
      <TableCell className="text-secondary dark:text-neutral-400 text-sm align-middle">
        {kb.description}
      </TableCell>
      <TableCell className="w-[220px] align-middle">
        <div className="flex items-center gap-2 w-full">
          {!disabled && (
            <Button
              variant="ghost"
              size="icon"
              className="h-6 w-6 text-secondary dark:text-neutral-400 hover:text-primary dark:hover:text-neutral-200"
              onClick={handleNavigateToKnowledgeBase}
              title="View knowledge base"
            >
              <ExternalLink className="h-3 w-3" />
            </Button>
          )}
          <Badge variant="secondary" className="bg-background-secondary dark:bg-neutral-700/50">
            {kb.document_count} documents
          </Badge>
        </div>
      </TableCell>
    </TableRow>
  );
};

interface KBTableProps {
  knowledgeBases: KnowledgeBase[];
  selectedKBs?: string[];
  onSelect?: (kb: KnowledgeBase, checked: boolean) => void;
  disabled?: boolean;
  showHeader?: boolean;
}

const KBTable = ({
  knowledgeBases,
  selectedKBs,
  onSelect,
  disabled,
  showHeader = true,
}: KBTableProps) => {
  function isSelected(kb: KnowledgeBase) {
    return selectedKBs?.includes(kb.id);
  }

  return (
    <Table>
      {showHeader && (
        <TableHeader>
          <TableRow>
            <TableHead className="w-[28px]"></TableHead>
            <TableHead>Name</TableHead>
            <TableHead>Description</TableHead>
            <TableHead className="w-[220px]">Documents</TableHead>
          </TableRow>
        </TableHeader>
      )}
      <TableBody>
        {knowledgeBases.map((kb) => (
          <KBTableRow
            key={kb.id}
            kb={kb}
            isSelected={isSelected(kb)}
            onSelect={onSelect ? (checked) => onSelect(kb, checked) : undefined}
            disabled={disabled}
          />
        ))}
      </TableBody>
    </Table>
  );
};

// Main modal component
export const AttachKnowledgeBaseModal = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const dispatch = useDispatch();
  const router = useRouter();

  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const isAgentDisabled = useIsAgentLocked(selectedAgent);

  const knowledgeBases = useSelector((state: RootState) => state.knowledge_base.knowledge_bases);
  const [searchQuery, setSearchQuery] = React.useState('');
  const [selectedKBs, setSelectedKBs] = React.useState<string[]>(
    selectedAgent?.rag_config.kb_configs.map((kb) => kb.kb_id) || [],
  );
  const [open, setOpen] = React.useState(false);
  const closeRef = React.useRef<HTMLButtonElement>(null);

  const teamId = selectedAgent?.agent_template?.team ?? undefined;

  useEffect(() => {
    if (!accessToken || !selectedAgent) return;

    async function fetchKnowledgeBases() {
      const data: KnowledgeBase[] = await getAllKnowledgeBases(accessToken as string, teamId);
      dispatch(setKnowledgeBases({ knowledgeBases: data }));
    }

    fetchKnowledgeBases();
  }, [accessToken, teamId, selectedAgent?.id, dispatch]);

  if (!selectedAgent) {
    router.push(APP_ROUTES.AGENTS.ROOT);
    return null;
  }

  const filteredKBs = knowledgeBases.filter(
    (kb) =>
      kb.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      (kb.description?.toLowerCase() || '').includes(searchQuery.toLowerCase()),
  );

  const availableKBs = filteredKBs.filter((kb) => kb.document_count > 0);
  const emptyKBs = filteredKBs.filter((kb) => kb.document_count === 0);
  const allKBsHaveDocuments = emptyKBs.length === 0;

  function handleKBSelect(kb: KnowledgeBase, checked: boolean) {
    setSelectedKBs(checked ? [...selectedKBs, kb.id] : selectedKBs.filter((id) => id !== kb.id));
  }

  function handleAttach() {
    if (!selectedAgent) return;
    const kbConfigs: KBConfig[] = selectedKBs.map((kbId) => {
      const existingKBConfig = selectedAgent.rag_config.kb_configs.find((kb) => kb.kb_id === kbId);
      return existingKBConfig ? existingKBConfig : { kb_id: kbId, priority: 1, num_docs: 1 };
    });

    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        rag_config: {
          ...prevState.rag_config,
          kb_configs: kbConfigs,
        },
      };
    });

    closeRef.current?.click();
  }

  async function handleCreateKnowledgeBase() {
    router.push(`${APP_ROUTES.KNOWLEDGE.ROOT}?isOpenCreate=true`);
  }

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button size="sm" disabled={isAgentDisabled}>
          <Plus className="h-4 w-4" />
          <span>Manage knowledge bases</span>
        </Button>
      </DialogTrigger>
      <DialogContent className="sm:max-w-[800px] bg-background-secondary dark:bg-neutral-900 border-border overflow-hidden flex flex-col max-h-[90vh]">
        <DialogHeader>
          <DialogTitle>Attach knowledge bases</DialogTitle>
          <DialogDescription className="text-secondary dark:text-neutral-400">
            Select knowledge bases to attach to this agent. The agent will use these knowledge bases
            to generate responses.
          </DialogDescription>
        </DialogHeader>

        {!allKBsHaveDocuments && <EmptyKBAlert />}

        {availableKBs.length > 1 && <SearchInput value={searchQuery} onChange={setSearchQuery} />}

        <ScrollArea className="h-[400px] rounded-md border border-border">
          {availableKBs.length > 0 ? (
            <>
              <KnowledgeBaseSectionHeader icon={FileText} title="Available knowledge bases" />
              <KBTable
                knowledgeBases={availableKBs}
                selectedKBs={selectedKBs}
                onSelect={handleKBSelect}
              />
            </>
          ) : (
            <EmptyCard
              header={'No knowledge bases yet'}
              description={
                'Create your first knowledge base to enhance your agents with external information'
              }
              icon={FileText}
              buttons={[
                {
                  label: 'Create a knowledge base',
                  onClick: handleCreateKnowledgeBase,
                  disabled: isAgentDisabled,
                },
              ]}
            />
          )}

          {emptyKBs.length > 0 && (
            <>
              <KnowledgeBaseSectionHeader
                icon={FileText}
                title="Empty knowledge bases"
                showTooltip
              />
              <KBTable knowledgeBases={emptyKBs} disabled showHeader={false} />
            </>
          )}
        </ScrollArea>

        {availableKBs.length > 0 && (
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
            <Button onClick={handleAttach} disabled={isAgentDisabled}>
              Save changes
            </Button>
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
};
