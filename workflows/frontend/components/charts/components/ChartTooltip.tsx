import { formatNumber } from '@/app/utils/numbers';
import { DateRangeValue } from '@/components/ui/date-range-picker';
import { getChartTooltipDate } from '@/lib/charts/getChartTooltipDate';
import { stringToSentenceCase } from '@/lib/strings/stringToSentenceCase';

interface ChartTooltipProps {
  payload?: any[];
  label?: string;
  timeRange?: DateRangeValue;
  timeRangeStart?: number;
  timeRangeEnd?: number;
  valueFormatter?: (value: number) => string;
  selectedKeys?: string[];
  tooltipTitle?: (label: string) => string;
  timezone: string;
}

export const ChartTooltip = ({
  payload,
  label,
  timeRange,
  timeRangeStart,
  timeRangeEnd,
  valueFormatter = formatNumber,
  selectedKeys = [],
  tooltipTitle,
  timezone,
}: ChartTooltipProps) => {
  if (!payload?.length) {
    return null;
  }

  // Filter and sort payload by value in descending order
  const sortedPayload = [...payload]
    .filter((entry) => {
      return (
        selectedKeys.length === 0 ||
        selectedKeys.includes(entry.name) ||
        selectedKeys.includes(entry.dataKey as string)
      );
    })
    .sort((a, b) => (b.value as number) - (a.value as number))
    .map((entry) => {
      // If we're showing a weighted rate bar, use the original percentage value for the tooltip
      if (
        entry.payload._totalWeightedRate !== undefined &&
        entry.dataKey &&
        typeof entry.dataKey === 'function'
      ) {
        // Try to get the original value from the payload
        const originalKey = Object.keys(entry.payload).find(
          (k) => typeof entry.payload[k] === 'object' && entry.payload[k]?.id === entry.name,
        );

        if (originalKey && entry.payload[originalKey]?.value !== undefined) {
          return {
            ...entry,
            value: entry.payload[originalKey].value,
          };
        }
      }
      return entry;
    })
    .filter((entry) => {
      // In comparison mode, filter out entries where both values are 0
      const hasComparison = entry.comparisonValue !== undefined && entry.version;
      if (hasComparison) {
        const mainValue = entry.value as number;
        const compValue = entry.comparisonValue as number;
        return mainValue !== 0 || compValue !== 0;
      }
      // In non-comparison mode, keep all entries (original behavior)
      return true;
    });

  return (
    <div className="rounded-lg border border-border/40 bg-background p-2 shadow-xl backdrop-blur-sm z-100">
      {label && (
        <p className="mb-2 text-xs font-medium text-muted-foreground">
          {tooltipTitle
            ? tooltipTitle(label!)
            : stringToSentenceCase(
                getChartTooltipDate({
                  timestamp: label!,
                  timezone: timezone,
                  timeRange: timeRange,
                  timeRangeStart: timeRangeStart,
                  timeRangeEnd: timeRangeEnd,
                }),
              )}
        </p>
      )}
      {sortedPayload.map((entry, index) => {
        // Check if this is a Sankey chart tooltip (has stepCounts)
        const isSankeyTooltip =
          entry.payload?.stepCounts && Array.isArray(entry.payload.stepCounts);

        // Check if this entry has comparison data
        const hasComparison = entry.comparisonValue !== undefined && entry.version;

        if (isSankeyTooltip) {
          // Handle multi-line names for Sankey chart
          const nameLines = entry.name.split('\n');
          const stepCounts = entry.payload.stepCounts;

          return nameLines.map((line: string, lineIndex: number) => {
            const stepCount = stepCounts[lineIndex];

            return (
              <div
                key={`${index}-${lineIndex}`}
                className="flex items-center justify-between gap-8 py-1"
              >
                <div className="flex items-center gap-4 flex-1">
                  {lineIndex === 0 && (
                    <div
                      className="h-2 w-2 rounded-full flex-shrink-0"
                      style={{ backgroundColor: entry.color }}
                    />
                  )}
                  {lineIndex > 0 && <div className="w-2 flex-shrink-0" />}
                  <span className="text-xs font-medium">
                    {lineIndex === 0 ? stringToSentenceCase(line) : line}
                  </span>
                </div>
                {stepCount !== undefined && (
                  <span className="ml-4 text-xs text-muted-foreground font-mono flex-shrink-0">
                    {valueFormatter(stepCount)}
                  </span>
                )}
              </div>
            );
          });
        } else if (hasComparison) {
          // Show main value and comparison value side-by-side with version labels
          return (
            <div key={index} className="py-1">
              <div className="flex items-center gap-2 mb-0.5">
                <div className="h-2 w-2 rounded-full" style={{ backgroundColor: entry.color }} />
                <span className="text-xs font-medium">{stringToSentenceCase(entry.name)}:</span>
              </div>
              <div className="ml-4 flex gap-4">
                <div className="flex items-center gap-1">
                  <span className="text-xs text-purple-400">
                    {entry.mainVersion ? `v${entry.mainVersion}:` : 'Current:'}
                  </span>
                  <span className="text-xs text-muted-foreground">
                    {valueFormatter(entry.value as number)}
                  </span>
                </div>
                <div className="w-px bg-slate-600/50" />
                <div className="flex items-center gap-1">
                  <span className="text-xs text-purple-400">v{entry.version}:</span>
                  <span className="text-xs text-muted-foreground">
                    {valueFormatter(entry.comparisonValue as number)}
                  </span>
                </div>
              </div>
            </div>
          );
        } else {
          // Regular tooltip format (unchanged)
          return (
            <div key={index} className="flex items-center gap-2 py-1">
              <div className="h-2 w-2 rounded-full" style={{ backgroundColor: entry.color }} />
              <span className="text-xs font-medium">{stringToSentenceCase(entry.name)}:</span>
              <span className="text-xs text-muted-foreground">
                {valueFormatter(entry.value as number)}
              </span>
            </div>
          );
        }
      })}
    </div>
  );
};
