import { TrendMetrics } from '@/components/metrics/TrendMetrics';
import { TrendMetric } from '@/components/metrics/types';
import { TextSlider } from '@/components/buttons/toggleButtons/TextSlider';
import { ChartDisplayMore } from '@/components/charts/components/ChartDisplayMore';
import { Body, Heading5, Heading6 } from '@/components/typography/brand';
import { stringToSentenceCase } from '@/lib/strings/stringToSentenceCase';

interface ChartHeaderProps {
  title: React.ReactNode;
  metrics?: TrendMetric[];
  legendKeys?: string[];
  legendColors?: string[];
  maxVisibleLegends?: number;
  toggleOptions?: string[];
  selectedToggle?: string;
  onToggleChange?: (option: string) => void;
  showMore?: {
    showAll: boolean;
    onToggle: (show: boolean) => void;
  };
  size?: 'small' | 'default';
  className?: string;
  rightSlot?: React.ReactNode;
}

export const ChartHeader = ({
  title,
  metrics,
  toggleOptions,
  selectedToggle,
  onToggleChange,
  showMore,
  size = 'default',
  className,
  rightSlot,
}: ChartHeaderProps) => {
  return (
    <div className="flex w-full">
      <div className="flex-grow">
        <Body className="text-primary">
          {typeof title === 'string' ? stringToSentenceCase(title) : title}
        </Body>
        {metrics && metrics.length > 0 && (
          <div className="">
            <TrendMetrics metrics={metrics} size={size} useNeutral={false} />
          </div>
        )}
      </div>
      <div className="gap-2 opacity-100 duration-200">
        {rightSlot}
        {toggleOptions && selectedToggle && onToggleChange && (
          <TextSlider options={toggleOptions} value={selectedToggle} onChange={onToggleChange} />
        )}
        {showMore && (
          <div className="min-w-120">
            <ChartDisplayMore showAll={showMore.showAll} onToggle={showMore.onToggle} />
          </div>
        )}
      </div>
    </div>
  );
};
