import { TableCell } from '@/components/ui/table';
import { cn } from '@/lib/utils';

interface BadgeCellProps {
  text: string;
  className?: string;
  variant?: 'chat' | 'reasoning' | 'voice' | 'default' | 'multimodal';
}

export const BadgeCell = ({ text, className, variant = 'default' }: BadgeCellProps) => {
  const getVariantStyles = () => {
    switch (variant) {
      case 'chat':
        return 'bg-blue-500/5 text-blue-400 border-blue-500/20 w-[90px]';
      case 'reasoning':
        return 'bg-purple-500/5 text-purple-400 border-purple-500/20 w-[90px]';
      case 'voice':
        return 'bg-orange-500/5 text-orange-400 border-orange-500/20 w-[90px]';
      case 'multimodal':
        return 'bg-indigo-500/5 text-indigo-400 border-indigo-500/20 w-[90px]';
      default:
        return 'bg-gray-100 text-gray-700';
    }
  };

  return (
    <div
      className={cn(
        'inline-flex items-center justify-center px-2 py-1 rounded-md text-xs border w-[80px]',
        getVariantStyles(),
        className,
      )}
    >
      {text}
    </div>
  );
};
