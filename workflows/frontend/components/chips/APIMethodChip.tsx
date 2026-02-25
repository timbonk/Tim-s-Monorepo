import { cn } from '@/lib/utils';
import { Badge } from '../ui/badge';

interface APIMethodChipProps {
  method: string;
}

export const APIMethodChip = ({ method }: APIMethodChipProps) => {
  const getMethodStyles = (method: string) => {
    switch (method.toUpperCase()) {
      case 'GET':
        return 'bg-blue-500/20 text-blue-400';
      case 'POST':
        return 'bg-green-500/20 text-green-400';
      case 'DELETE':
        return 'bg-red-500/20 text-red-400';
      case 'PUT':
      case 'PATCH':
        return 'bg-brand-500/20 text-brand-400';
      default:
        return 'bg-neutral-700/50 text-neutral-400';
    }
  };

  return (
    <Badge variant="secondary" className={cn(getMethodStyles(method))}>
      {method.toUpperCase()}
    </Badge>
  );
};
