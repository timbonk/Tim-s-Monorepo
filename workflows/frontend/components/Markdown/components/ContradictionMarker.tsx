import { useComponentsContext } from '@blocknote/react';
import { AlertTriangle } from 'lucide-react';
import { useAtom } from 'jotai';
import { selectedAgentAtom } from '@/jotai/agents';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
import {
  Agent,
  ContradictionResponse,
  ContradictingFactBlockNote,
} from '@/app/(dashboard)/agents/types';
import { BodySmall } from '@/components/typography/brand';

interface ContradictionMarkerProps {
  blockId: string;
  contradiction: string;
}

// Custom Side Menu icon for contradictions
export const ContradictionMarker = ({ blockId, contradiction }: ContradictionMarkerProps) => {
  const Components = useComponentsContext();
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);

  if (!Components) {
    return null;
  }

  const handleResolve = () => {
    if (!selectedAgent?.policies?.contradictions) return;

    // Find the specific contradiction that contains this block ID
    const contradictionToRemove = selectedAgent.policies.contradictions.contradictions.find(
      (contradiction: ContradictionResponse) =>
        contradiction.contradicting_facts.some(
          (fact: ContradictingFactBlockNote) => fact.block_note_id === blockId,
        ),
    );

    if (!contradictionToRemove) return;

    // Update the agent state
    setSelectedAgent((prev: Agent | null) => {
      if (!prev || !prev.policies) return prev;

      const updatedContradictions = prev.policies.contradictions.contradictions.filter((c) =>
        c.contradicting_facts.every((f) => f.block_note_id !== blockId),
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
  };

  return (
    <TooltipProvider>
      <Tooltip delayDuration={0}>
        <TooltipTrigger asChild>
          <Components.SideMenu.Button
            label="Contradiction"
            icon={<AlertTriangle size={8} color="yellow" />}
            className="hover:bg-background-secondary hover:cursor-pointer"
            onClick={handleResolve}
          />
        </TooltipTrigger>
        <TooltipContent side="bottom" align="start" className="max-w-[300px] z-[999]">
          <BodySmall>
            <span>
              {contradiction}
              {'  '}
              <span className="text-tooltip-text/70">Click icon to resolve contradiction.</span>
            </span>
          </BodySmall>
        </TooltipContent>
      </Tooltip>
    </TooltipProvider>
  );
};
