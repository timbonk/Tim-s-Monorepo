import { LucideIcon } from 'lucide-react';
import { cn } from '@/lib/utils';
import { BodySmall } from '@/components/typography/brand';

interface QAFlagCardProps {
  label: string;
  icon: LucideIcon;
  total: number;
  p0Count: number;
  percentage?: number; // Percentage of total tickets
  color: 'red' | 'orange' | 'purple' | 'yellow' | 'blue';
  isSelected: boolean;
  onClick: () => void;
  tooltip: string;
}

const iconBackgrounds = {
  red: 'bg-gradient-to-br from-red-500 to-red-600',
  orange: 'bg-gradient-to-br from-orange-500 to-orange-600',
  purple: 'bg-gradient-to-br from-purple-500 to-purple-600',
  yellow: 'bg-gradient-to-br from-yellow-500 to-yellow-600',
  blue: 'bg-gradient-to-br from-blue-500 to-blue-600',
};

export const QAFlagCard: React.FC<QAFlagCardProps> = ({
  label,
  icon: Icon,
  total,
  p0Count,
  percentage,
  color,
  isSelected,
  onClick,
  tooltip,
}) => {
  return (
    <button
      onClick={onClick}
      className={cn(
        'px-5 py-4 bg-gradient-to-t from-neutral-400/10 dark:from-slate-500/10 to-transparent backdrop-blur-xl rounded-xl',
        'flex flex-col shadow-lg border border-border/60 transition-all duration-200',
        'hover:from-neutral-400/15 dark:hover:from-slate-500/15 hover:to-transparent hover:cursor-pointer hover:scale-[1.02]',
        'min-h-[160px]',
        isSelected &&
          'ring-2 ring-primary/40 border-primary/30 from-neutral-400/20 dark:from-slate-500/20',
      )}
    >
      {/* Icon and Selection Indicator */}
      <div className="flex items-center justify-between mb-4">
        <div
          className={cn(
            'rounded-lg p-2.5 flex items-center justify-center shadow-md',
            iconBackgrounds[color],
          )}
        >
          <Icon className="h-4 w-4 text-white" strokeWidth={2.5} />
        </div>
        {isSelected && (
          <div className="h-2 w-2 rounded-full bg-primary animate-pulse shadow-lg shadow-primary/50" />
        )}
      </div>

      {/* Main Metric with Percentage */}
      <div className="flex items-baseline gap-2 mb-1">
        <div className="text-3xl font-bold text-primary">{total}</div>
        {percentage !== undefined && (
          <div className="text-lg font-semibold text-secondary">({percentage.toFixed(1)}%)</div>
        )}
      </div>

      {/* P0 Subcounter */}
      {p0Count > 0 && (
        <BodySmall className="text-red-400 font-medium mb-3">+{p0Count} critical</BodySmall>
      )}

      {/* Label */}
      <BodySmall className="mb-1.5 text-secondary font-medium text-left mt-2">{label}</BodySmall>

      {/* Description */}
      <p className="text-xs text-secondary/80 leading-relaxed text-left">{tooltip}</p>
    </button>
  );
};
