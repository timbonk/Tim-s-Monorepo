import { Card } from '@/components/ui/card';
import { cn } from '@/lib/utils';

export const ChartSkeleton = ({
  minHeight,
  className,
  secondaryClassName,
  label,
}: {
  minHeight?: number;
  className?: string;
  secondaryClassName?: string;
  label?: string;
}) => {
  return (
    <Card
      className={cn(
        `relative bg-background-secondary transition-all duration-100 border border-border/30 rounded-xl overflow-hidden h-full ${minHeight ? `min-h-[${minHeight}px]` : ''}`,
        className,
      )}
    >
      <div className={cn('absolute inset-0 bg-skeleton animate-pulse', secondaryClassName)} />
      {label && (
        <div className="absolute inset-0 flex items-center justify-center pointer-events-none">
          <div className="px-3 py-1.5 rounded-md bg-background/70 backdrop-blur-sm border border-border text-muted-foreground text-sm sm:text-base md:text-lg font-medium shadow-sm">
            {label}
          </div>
        </div>
      )}
    </Card>
  );
};
