import { BodySmall } from '@/components/typography/brand';
import { Button } from '@/components/ui/button';
import { useAtom } from 'jotai';
import { activeFileAtom, selectedAgentAtom } from '@/jotai/agents';
import {
  ContradictionResponse,
  ContradictingFactBlockNote,
  AgentDetailFiles,
  AgentDetailFolders,
} from '@/app/(dashboard)/agents/types';
import { ChevronDown, ChevronUp } from 'lucide-react';
import { useState } from 'react';
import { cn } from '@/lib/utils';
import { Agent } from '@/app/(dashboard)/agents/types';
import { useRouter } from 'next/navigation';
import { APP_ROUTES } from '@/app/routes';

interface ContradictionWarningProps {
  policyName: string;
  goToBlock?: (blockId: string) => void;
}

export const ContradictionWarning = ({ policyName, goToBlock }: ContradictionWarningProps) => {
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const [activeFile, setActiveFile] = useAtom(activeFileAtom);
  const [isExpanded, setIsExpanded] = useState(false);

  const router = useRouter();

  // Get contradictions for this policy
  const contradictions = selectedAgent?.policies?.contradictions?.contradictions || [];
  const policyContradictions = contradictions.filter((contradiction: ContradictionResponse) =>
    contradiction.contradicting_facts.some((fact: ContradictingFactBlockNote) => {
      // Check if the fact is in the current policy
      if (fact.scenario_name === policyName) return true;

      // Check if the fact is in brand template and we're in brand
      if (
        fact.scenario_name === AgentDetailFiles.BRAND + '_template' &&
        policyName === AgentDetailFiles.BRAND
      )
        return true;

      // Check if the fact is in rules template and we're in rules
      if (
        fact.scenario_name === AgentDetailFiles.RULES + '_template' &&
        policyName === AgentDetailFiles.RULES
      )
        return true;

      // Check if the fact is in supporting docs
      if (selectedAgent?.policies?.supporting_docs?.some((doc) => doc.name === fact.scenario_name))
        return true;

      // Check if the fact is in scenarios
      if (
        selectedAgent?.policies?.scenarios?.some((scenario) => scenario.name === fact.scenario_name)
      )
        return true;

      // Check if the fact is in any scenario that contains brand or rules
      if (
        fact.scenario_name.includes(AgentDetailFiles.BRAND) ||
        fact.scenario_name.includes(AgentDetailFiles.RULES)
      )
        return true;

      return false;
    }),
  );

  if (policyContradictions.length === 0) return null;

  const handleGoToContradiction = (fact: ContradictingFactBlockNote) => {
    // If the contradiction is in a different file, switch to that file
    if (fact.scenario_name !== activeFile.file) {
      let folder = '';
      let file = fact.scenario_name;

      // Check if it's in supporting_docs
      if (selectedAgent?.policies?.supporting_docs?.some((doc) => doc.name === file)) {
        folder = AgentDetailFolders.POLICY_SUPPORTING_DOCS;
      }
      // Check if it's in scenarios
      else if (selectedAgent?.policies?.scenarios?.some((scenario) => scenario.name === file)) {
        folder = AgentDetailFolders.POLICY_SCENARIOS;
      }
      // Check if it's brand or rules template
      else if (file === AgentDetailFiles.BRAND + '_template') {
        folder = AgentDetailFolders.POLICIES;
        file = AgentDetailFiles.BRAND;
      } else if (file === AgentDetailFiles.RULES + '_template') {
        folder = AgentDetailFolders.POLICIES;
        file = AgentDetailFiles.RULES;
      }

      if (!selectedAgent || !folder) return;
      setActiveFile({ folder, file, section: '' });
      router.push(APP_ROUTES.AGENTS.DETAIL.TAB(folder + '_' + file, selectedAgent.id));
    }
    if (goToBlock) {
      setTimeout(() => goToBlock(fact.block_note_id), 100);
    }
  };

  return (
    <div className="rounded-md mb-4">
      <div
        className="flex items-start justify-between p-3 hover:cursor-pointer bg-background-secondary"
        onClick={() => setIsExpanded((prevState) => !prevState)}
      >
        <BodySmall isSecondary={true} className="flex-1 text-primary">
          This policy has contradictions that may lead to poor agent performance. Mark
          contradictions as resolved by hovering over the contradiction's alert icon in the side
          menu of this policy.
          {!isExpanded ? ' Click here to view details.' : ''}
        </BodySmall>
        <Button
          variant="ghost"
          size="sm"
          className="ml-2"
          onClick={() => setIsExpanded((prevState) => !prevState)}
          disabled={true}
        >
          {isExpanded ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
        </Button>
      </div>

      {isExpanded && (
        <div className="space-y-0">
          {policyContradictions.map((contradiction: ContradictionResponse, index: number) => {
            const bgColor = index % 2 !== 1 ? 'bg-background-secondary' : 'bg-background-secondary';
            return (
              <div
                key={index}
                className={cn(
                  `w-full py-3 ${bgColor} box-border border-t border-yellow-500/30 px-4 overflow-hidden ${index + 1 === policyContradictions?.length && 'rounded-b-md'}`,
                )}
              >
                <BodySmall className="mb-2">
                  <span className="cursor-default mr-20">{contradiction.contradiction}</span>
                  <span
                    className="absolute right-6 text-secondary hover:text-yellow-400 cursor-pointer hover:underline"
                    onClick={() => {
                      if (!selectedAgent?.policies?.contradictions) return;

                      // Find the specific contradiction that contains this block ID
                      const contradictionToRemove =
                        selectedAgent.policies.contradictions.contradictions.find(
                          (c: ContradictionResponse) =>
                            c.contradiction === contradiction.contradiction,
                        );

                      if (!contradictionToRemove) return;

                      // Update the agent state
                      setSelectedAgent((prev: Agent | null) => {
                        if (!prev || !prev.policies) return prev;

                        const updatedContradictions =
                          prev.policies.contradictions.contradictions.filter(
                            (c) => c.contradiction !== contradiction.contradiction,
                          );

                        return {
                          ...prev,
                          policies: {
                            ...prev.policies,
                            contradictions: {
                              ...prev.policies.contradictions,
                              contradictions: updatedContradictions,
                            },
                          },
                        };
                      });
                    }}
                  >
                    [Resolve]
                  </span>
                </BodySmall>
                {contradiction.contradicting_facts.map(
                  (fact: ContradictingFactBlockNote, factIndex: number) => (
                    <div key={factIndex} className="mb-2">
                      <div className="flex items-start justify-between">
                        <BodySmall isSecondary={true} className="w-4 items-start">
                          -
                        </BodySmall>
                        <BodySmall isSecondary={true} className="flex-1">
                          <span
                            className={
                              fact.block_note_id !== '' ? 'cursor-pointer hover:underline' : ''
                            }
                            onClick={() => handleGoToContradiction(fact)}
                            title="Go to block in markdown"
                          >
                            Match #{factIndex + 1} ({fact.scenario_name.replace('_template', '')}
                            ): {fact.exact_string_match}
                          </span>
                        </BodySmall>
                      </div>
                    </div>
                  ),
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
