import { cn } from '@/lib/utils';
import { DollarSign, Phone, MessageSquare } from 'lucide-react';

interface BillingMetricCardProps {
  label: string;
  value: number;
  color?: 'blue' | 'purple' | 'green' | 'orange';
  description?: string;
}

const iconMap = {
  'Total Calls': Phone,
  'Billed Minutes': Phone,
  'SMS Sent': MessageSquare,
};

const colorClasses = {
  blue: 'from-blue-500 to-blue-600',
  purple: 'from-purple-500 to-purple-600',
  green: 'from-green-500 to-green-600',
  orange: 'from-orange-500 to-orange-600',
};

export const BillingMetricCard: React.FC<BillingMetricCardProps> = ({
  label,
  value,
  color = 'blue',
  description,
}) => {
  const Icon = iconMap[label as keyof typeof iconMap] || DollarSign;

  return (
    <div
      className="px-5 py-4 bg-gradient-to-t from-neutral-400/10 dark:from-slate-500/10 to-transparent backdrop-blur-xl rounded-xl
                       flex flex-col shadow-lg border border-border/60 transition-all duration-200
                       hover:from-neutral-400/15 dark:hover:from-slate-500/15 hover:to-transparent hover:scale-[1.02]"
    >
      {/* Icon */}
      <div className="flex items-center justify-between mb-4">
        <div
          className={cn(
            'rounded-lg p-2.5 flex items-center justify-center shadow-md bg-gradient-to-br',
            colorClasses[color],
          )}
        >
          <Icon className="h-4 w-4 text-white" strokeWidth={2.5} />
        </div>
      </div>

      {/* Value */}
      <div className="text-3xl font-bold text-primary mb-2">{value.toLocaleString()}</div>

      {/* Label */}
      <div className="text-sm font-medium text-secondary mb-1">{label}</div>

      {/* Description */}
      {description && <p className="text-xs text-secondary/80 leading-relaxed">{description}</p>}
    </div>
  );
};
