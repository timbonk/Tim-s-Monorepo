'use client';

import { DocumentSelection } from '../../data-sources';
import { KnowledgeBase } from '@/app/(dashboard)/knowledge/types';
import { APP_ROUTES } from '@/app/routes';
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
import { useRouter } from 'next/navigation';
import * as React from 'react';
import { useAtom } from 'jotai';
import { selectedAgentAtom } from '@/jotai/agents';
import { useIsAgentLocked } from '@/app/(dashboard)/agents/hooks/useIsAgentLocked';

interface KnowledgeBaseDetailsCardProps {
  kb: KnowledgeBase;
}

export const KnowledgeDetailsCard = ({ kb }: KnowledgeBaseDetailsCardProps) => {
  const router = useRouter();
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const isAgentDisabled = useIsAgentLocked(selectedAgent);

  const [priority, setPriority] = React.useState(3);
  const [selectedDocs, setSelectedDocs] = React.useState(
    selectedAgent?.rag_config.kb_configs.find((kbConfig) => kbConfig.kb_id === kb.id)?.num_docs ||
      0,
  );
  const [showDetachConfirmation, setShowDetachConfirmation] = React.useState(false);

  // route to root if agent is not found
  if (!selectedAgent) {
    router.push(APP_ROUTES.AGENTS.ROOT);
    return null;
  }

  function handlePriorityChange(value: number) {
    if (!selectedAgent) return;

    //  Update ragConfig.kb_configs with the new priority
    const updatedKBConfigs = selectedAgent.rag_config.kb_configs.map((kbConfig) =>
      kbConfig.kb_id === kb.id ? { ...kbConfig, priority: value } : kbConfig,
    );
    // Save the updated KB Configs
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
    // Update the priority state
    setPriority(value);
  }

  function handleSelectedDocsChange(value: number) {
    if (!selectedAgent) return;

    setSelectedDocs(value);
    // Update the ragConfig.kb_configs with the new selectedDocs
    const updatedKBConfigs = selectedAgent.rag_config.kb_configs.map((kbConfig) =>
      kbConfig.kb_id === kb.id ? { ...kbConfig, num_docs: value } : kbConfig,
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
    <div className="p-4 space-y-6">
      <div className="grid gap-6">
        {/* Document Selection */}
        <DocumentSelection
          total={kb.documents.length}
          selected={selectedDocs}
          onChange={handleSelectedDocsChange}
        />

        {/* Priority section */}
        {/* <div className="space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-sm font-medium">Document priority</span>
          </div>
          <PriorityButtons
            priority={priority}
            onChange={handlePriorityChange}
          />
          <p className="text-xs text-secondary dark:text-neutral-400">
            Higher priority documents are used more frequently when generating
            responses
          </p>
        </div> */}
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
              disabled={isAgentDisabled}
            >
              Detach
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
};
