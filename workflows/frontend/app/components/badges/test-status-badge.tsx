import { TestResultStatus } from '@/app/(dashboard)/agents/types';
import { Badge } from '@/components/ui/badge';

interface TestStatusBadgeProps {
  status: TestResultStatus;
  size?: 'default' | 'xs';
}

export const TestStatusBadge: React.FC<TestStatusBadgeProps> = ({ status, size = 'default' }) => {
  let colorClasses = 'bg-neutral-800 text-muted-foreground border-border';
  let label: string = status;
  let sizeClasses = size === 'xs' ? 'text-xs px-1 py-0 h-4' : '';

  switch (status) {
    case TestResultStatus.PASSED:
      colorClasses = 'bg-green-950/20 text-green-400 border-green-900';
      label = 'Passed';
      break;
    case TestResultStatus.FAILED:
      colorClasses = 'bg-red-950/20 text-red-400 border-red-900';
      label = 'Failed';
      break;
    case TestResultStatus.DEVIATED:
      colorClasses = 'bg-yellow-950/20 text-yellow-400 border-yellow-900';
      label = 'Deviated';
      break;
  }

  return <Badge className={`${colorClasses} ${sizeClasses}`}>{label}</Badge>;
};
