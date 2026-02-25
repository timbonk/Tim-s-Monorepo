'use client';

import { useState, useEffect, useCallback, useMemo } from 'react';
import { Button } from '@/components/ui/button';
import { useAtom } from 'jotai';
import { activeFileAtom, selectedAgentAtom } from '@/jotai/agents';
import { toast } from 'sonner';
import { stringToSentenceCase } from '@/lib/strings/stringToSentenceCase';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
} from '@/components/ui/dialog';
import { getVariableStoreKeys } from '@/lib/blocknote/schema';
import type { BlockNote, ScenarioBlockNote } from '@/app/(dashboard)/agents/types';
import { MarkdownEditor } from '@/components/Markdown/DynamicEditor';
import { getAvailableActions } from '@/app/(dashboard)/agents/utils/getAvailableActions';
import { useIsAgentLocked } from '@/app/(dashboard)/agents/hooks/useIsAgentLocked';
import Link from 'next/link';

const ScenarioEditor = () => {
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const isAgentDisabled = useIsAgentLocked(selectedAgent);

  const [activeFile, setActiveFile] = useAtom(activeFileAtom);
  const [scenario, setScenario] = useState<ScenarioBlockNote | null>(null);
  const [showDeleteDialog, setShowDeleteDialog] = useState(false);
  const [localContent, setLocalContent] = useState<any>(null);
  const isSharedScenario = useMemo(() => scenario?.is_shared === true, [scenario]);

  // Handle content changes with debouncing
  const handleContentChange = useCallback(
    (content: any) => {
      // Fix the TypeScript error by adding a null check for scenario
      if (!scenario) {
        console.error('No scenario selected');
        return;
      }

      // Use requestAnimationFrame to defer state updates and avoid flushSync warnings
      requestAnimationFrame(() => {
        // Update the agent with proper immutability
        setSelectedAgent((prev: any) => {
          if (!prev || !prev.policies || !prev.policies.scenarios) return prev;

          // Create updated scenarios array with null check for scenario
          const updatedScenarios = prev.policies.scenarios.map((s: ScenarioBlockNote) => {
            // This is where the TypeScript error was occurring - scenario was possibly null
            if (s.name === scenario.name) {
              return {
                ...s,
                blocks: content,
              };
            }
            return s;
          });

          // Return new agent state with updated scenarios in the correct path
          return {
            ...prev,
            policies: {
              ...prev.policies,
              scenarios: updatedScenarios,
            },
          };
        });
      });
    },
    [scenario, setSelectedAgent],
  );

  // Build display scenarios (local + shared) for content lookup
  const mergedScenarios = useMemo(() => {
    const local = (selectedAgent?.policies?.scenarios || []) as ScenarioBlockNote[];
    const shared = (selectedAgent?.shared_policy_attachments || []).map((att) => ({
      name: att.template_name || att.resolved_version.name,
      blocks: att.resolved_version.blocks || [],
      has_diff_changes: false,
      is_shared: true,
      template_id: att.template_id,
      version_id: att.resolved_version.id,
    })) as ScenarioBlockNote[];
    return [...local, ...shared];
  }, [selectedAgent?.policies?.scenarios, selectedAgent?.shared_policy_attachments]);

  // Keep scenario editor in sync when switching files or when Atlas modifies blocks
  useEffect(() => {
    const typedScenarios = mergedScenarios;

    if (activeFile.folder === 'policies/scenarios') {
      let currentScenario = typedScenarios.find((s) => s.name === activeFile.file);

      if (!currentScenario) {
        currentScenario = typedScenarios.find(
          (s) => s.name.toLowerCase() === activeFile.file.toLowerCase(),
        );
      }

      if (currentScenario) {
        // Update when:
        // - switching to a different scenario, OR
        // - the underlying blocks changed (e.g. from Atlas str_replace), OR
        // - we have no local content yet
        const isSameScenario = scenario?.name === currentScenario.name;
        const hasBlockChanges = isSameScenario && scenario?.blocks !== currentScenario.blocks;

        if (!isSameScenario || hasBlockChanges || !localContent) {
          // Use requestAnimationFrame to defer state updates and avoid flushSync warnings
          requestAnimationFrame(() => {
            // Check if this scenario has any contradictions
            const hasContradictions = selectedAgent?.policies?.contradictions?.contradictions?.some(
              (contradiction) =>
                contradiction.contradicting_facts.some(
                  (fact) => fact.scenario_name === currentScenario!.name,
                ),
            );

            // Add has_contradictions property to the scenario using type assertion
            const scenarioWithContradictions: ScenarioBlockNote & {
              has_contradictions: boolean;
            } = {
              ...currentScenario,
              has_contradictions: !!hasContradictions,
            };

            setScenario(scenarioWithContradictions);
            setLocalContent(scenarioWithContradictions.blocks);
          });
        }
      }
    }
  }, [
    mergedScenarios,
    selectedAgent?.policies?.contradictions,
    activeFile.folder,
    activeFile.file,
    scenario?.name,
  ]);

  const handleDeleteScenario = () => {
    if (!scenario || !selectedAgent?.policies?.scenarios) return;

    // Remove the scenario
    const updatedScenarios = selectedAgent.policies?.scenarios.filter(
      (s: BlockNote) => s.name !== scenario.name,
    );

    // Update the agent with the correct path to scenarios
    setSelectedAgent((prev: any) => {
      if (!prev) return prev;
      return {
        ...prev,
        policies: {
          ...prev.policies,
          scenarios: updatedScenarios,
        },
      };
    });

    // Navigate to another scenario or the first file
    if (updatedScenarios.length > 0) {
      const firstScenario = updatedScenarios[0] as BlockNote;
      setActiveFile({
        folder: 'policies/scenarios',
        file: firstScenario.name,
        section: '',
      });
    } else {
      // Navigate to the first file in the first folder if no scenarios left
      setActiveFile({ folder: 'policies', file: 'rules', section: '' });
    }

    setShowDeleteDialog(false);
    toast.success(`Scenario "${scenario.name}" deleted`);
  };

  if (!scenario) {
    return (
      <div className="p-4">
        <p>No scenario selected. Please select a scenario from the sidebar.</p>
      </div>
    );
  }

  return (
    <div className="w-full h-full flex flex-col">
      {isSharedScenario && (
        <div className="mb-2 px-4 py-2 bg-purple-500/10 border-l-4 border-purple-500 text-xs text-muted-foreground">
          This is a shared scenario (read-only).{' '}
          {scenario.template_id ? (
            <>
              <Link
                href={`/shared_policies/${scenario.template_id}`}
                className="font-semibold text-purple-400 hover:text-purple-300 underline"
              >
                Edit template
              </Link>{' '}
              to make changes.
            </>
          ) : (
            <span className="font-semibold text-purple-400">
              Contact your admin to make changes.
            </span>
          )}
        </div>
      )}
      <div className="h-full rounded-lg border overflow-auto">
        <MarkdownEditor
          key={scenario.name}
          value={localContent}
          onChange={handleContentChange}
          minHeight="calc(100vh - 76px)"
          headerHeight={100}
          mentionsList={getVariableStoreKeys(selectedAgent)}
          availableActions={getAvailableActions(selectedAgent)}
          disabled={
            isSharedScenario ||
            isAgentDisabled ||
            (selectedAgent?.policies?.diffs?.some(
              (diff) => diff.folder === 'policies/scenarios' && diff.file === scenario.name,
            ) ??
              false)
          }
        />
      </div>

      {/* Delete Confirmation Dialog */}
      <Dialog open={showDeleteDialog} onOpenChange={setShowDeleteDialog}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Delete Scenario</DialogTitle>
            <DialogDescription>
              Are you sure you want to delete the scenario "{stringToSentenceCase(scenario.name)}"?
              This action cannot be undone.
            </DialogDescription>
          </DialogHeader>
          <div className="flex justify-end space-x-2 pt-4">
            <Button
              variant="outline"
              onClick={() => setShowDeleteDialog(false)}
              disabled={isAgentDisabled}
            >
              Cancel
            </Button>
            <Button variant="destructive" onClick={handleDeleteScenario} disabled={isAgentDisabled}>
              Delete
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
};

export default ScenarioEditor;
