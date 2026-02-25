import { TestTube, Loader2 } from 'lucide-react';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
import { useAtomValue } from 'jotai';
import { activeFileAtom } from '@/jotai/agents';
import { selectedAgentAtom } from '@/jotai/agents';
import { BlockNote, TestCase, AgentDetailFiles, AgentDetailFolders } from '../../../types';
import { generateTestCases } from '../../../actions';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { toast } from 'sonner';
import { useState } from 'react';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

/**
 * Small icon button shown in the Agent header that allows users to generate
 * litmus test-cases for the currently open policy markdown. The button is only
 * rendered when the active file is a policy document (scenarios, supporting
 * docs, or one of the core policy markdown files).
 */
interface GenerateTestCasesButtonProps {
  onGenerated: (testCases: TestCase[]) => void;
  onError?: (error: Error) => void;
}

export const GenerateTestCasesButton = ({ onGenerated, onError }: GenerateTestCasesButtonProps) => {
  const activeFile = useAtomValue(activeFileAtom);
  const selectedAgent = useAtomValue(selectedAgentAtom);
  const accessToken = useAtomValue(activeOrgTokenAtom);

  const [isLoading, setIsLoading] = useState(false);

  // Determine whether the current file qualifies as a policy document for
  // which we can generate test-cases.
  const isPolicyDoc =
    activeFile.folder?.startsWith(AgentDetailFolders.POLICY_SCENARIOS) ||
    activeFile.folder?.startsWith(AgentDetailFolders.POLICY_SUPPORTING_DOCS) ||
    (activeFile.folder === AgentDetailFolders.POLICIES &&
      [AgentDetailFiles.RULES, AgentDetailFiles.BRAND, AgentDetailFiles.OVERRIDES].includes(
        activeFile.file as AgentDetailFiles,
      ));

  if (!isPolicyDoc) return null;

  // Resolve the BlockNote object for the currently open policy file.
  const resolveCurrentBlockNote = (): BlockNote | null => {
    if (!selectedAgent?.policies) return null;

    const policies = selectedAgent.policies;

    // Case 1: Core policy files under /policies
    if (activeFile.folder === AgentDetailFolders.POLICIES) {
      // Allowed core policy document filenames
      const coreDocKeys = [
        AgentDetailFiles.RULES,
        AgentDetailFiles.BRAND,
        AgentDetailFiles.OVERRIDES,
      ] as const;

      // Ensure the requested filename is a recognised core document
      if (coreDocKeys.includes(activeFile.file as (typeof coreDocKeys)[number])) {
        const note = policies[activeFile.file as (typeof coreDocKeys)[number]];
        return note ?? null; // Return null if not found to avoid undefined casts
      }

      return null; // Unrecognised core doc filename
    }

    // Case 2: Scenario-specific documents
    if (activeFile.folder === AgentDetailFolders.POLICY_SCENARIOS) {
      return policies.scenarios?.find((s) => s.name === activeFile.file) || null;
    }

    // Case 3: Supporting docs documents
    if (activeFile.folder === AgentDetailFolders.POLICY_SUPPORTING_DOCS) {
      return policies.supporting_docs?.find((d) => d.name === activeFile.file) || null;
    }

    return null;
  };

  const handleGenerate = async () => {
    if (isLoading) return; // guard against double-click

    const blockNote = resolveCurrentBlockNote();

    if (!blockNote) {
      toast.error('Unable to locate policy content for this file.');
      return;
    }

    if (!accessToken) {
      toast.error('Missing auth token');
      return;
    }

    try {
      setIsLoading(true);
      const testCases: TestCase[] = await generateTestCases(
        accessToken,
        blockNote,
        selectedAgent?.id,
      );
      onGenerated(testCases);
    } catch (err: any) {
      console.error('Failed to generate test cases', err);
      if (onError) {
        onError(err instanceof Error ? err : new Error('Failed to generate test cases'));
      } else {
        toast.error(err?.message || 'Failed to generate test cases');
      }
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <TooltipProvider>
      <Tooltip>
        <TooltipTrigger asChild>
          <Button
            variant="ghost"
            size="icon"
            onClick={handleGenerate}
            className={cn(
              'relative w-8 h-8 transition-all duration-200 hover:bg-hover text-muted-foreground hover:text-foreground',
            )}
            disabled={isLoading}
          >
            {isLoading ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <TestTube className="h-4 w-4" />
            )}
          </Button>
        </TooltipTrigger>
        <TooltipContent side="bottom" align="end">
          {isLoading ? 'Generating…' : 'Generate test cases'}
        </TooltipContent>
      </Tooltip>
    </TooltipProvider>
  );
};
