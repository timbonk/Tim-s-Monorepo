import { BodySmall } from '@/components/typography/brand';
import { useAtom } from 'jotai';
import { selectedAgentAtom } from '@/jotai/agents';

interface DiffWarningProps {
  policyName: string;
  folder: string;
}

export const DiffWarning = ({ policyName, folder }: DiffWarningProps) => {
  const [selectedAgent] = useAtom(selectedAgentAtom);

  // Check if there are diffs for this policy
  const hasDiffs = selectedAgent?.policies?.diffs?.some(
    (diff) => diff.folder === folder && diff.file === policyName,
  );

  if (!hasDiffs) return null;

  return (
    <div className="rounded-md mb-4 bg-background-secondary">
      <div className="flex items-start justify-between p-3">
        <BodySmall isSecondary={true} className="flex-1 text-primary">
          This policy has some suggestions. Resolve these suggestions before editing this policy or
          publishing this agent.
        </BodySmall>
      </div>
    </div>
  );
};
