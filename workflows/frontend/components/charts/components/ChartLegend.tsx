import { useEffect, useRef, useState } from 'react';
import { Button } from '@/components/ui/button';
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover';
import { LegendItem } from './LegendItem';

interface ChartLegendProps {
  keys: string[];
  colors: string[];
  maxVisible?: number;
  direction?: 'horizontal' | 'vertical';
  className?: string;
  onLegendClick?: (key: string) => void;
  selectedKeys?: string[];
  containerWidth?: number;
}

export const ChartLegend = ({
  keys,
  colors,
  maxVisible,
  direction = 'horizontal',
  className = '',
  onLegendClick,
  selectedKeys,
  containerWidth,
}: ChartLegendProps) => {
  const [visibleCount, setVisibleCount] = useState<number>(maxVisible || keys.length);
  const containerRef = useRef<HTMLDivElement>(null);
  const itemsContainerRef = useRef<HTMLDivElement>(null);
  const moreButtonRef = useRef<HTMLDivElement>(null);

  // Automatically calculate how many items can fit if maxVisible isn't provided
  useEffect((): void | (() => void) => {
    if (maxVisible || direction === 'vertical') return;

    const calculateVisibleCount = () => {
      if (!containerRef.current && !containerWidth) return;

      // Use provided containerWidth if available, otherwise measure the ref
      const width = containerWidth || containerRef.current?.offsetWidth || 0;

      // Create temporary elements to measure widths without affecting the DOM
      const tempDiv = document.createElement('div');
      tempDiv.style.position = 'absolute';
      tempDiv.style.visibility = 'hidden';
      tempDiv.style.display = 'flex';
      document.body.appendChild(tempDiv);

      // Clone all legend items into the temp div to measure them
      const itemWidths = keys.map((key, index) => {
        const tempItem = document.createElement('div');
        tempItem.className = 'legend-item';
        tempItem.innerHTML = `<span style="background-color:${colors[index]}"></span>${key}`;
        tempDiv.appendChild(tempItem);
        const width = tempItem.offsetWidth + 16; // width + margin
        return width;
      });

      // Cleanup
      document.body.removeChild(tempDiv);

      // Calculate how many items fit
      let totalWidth = 0;
      let count = 0;

      // First try to fit all items without a "more" button
      for (let i = 0; i < itemWidths.length; i++) {
        if (totalWidth + itemWidths[i] <= width * 0.98) {
          // Use 98% of container width
          totalWidth += itemWidths[i];
          count++;
        } else {
          break;
        }
      }

      // If we can fit all items, don't need a "more" button
      if (count === keys.length) {
        setVisibleCount(count);
        return;
      }

      // Otherwise, recalculate with space for the "more" button
      const moreButtonWidth = 100; // Approximate width of the "more" button
      totalWidth = 0;
      count = 0;

      for (let i = 0; i < itemWidths.length; i++) {
        if (totalWidth + itemWidths[i] + moreButtonWidth <= width * 0.98) {
          totalWidth += itemWidths[i];
          count++;
        } else {
          break;
        }
      }

      setVisibleCount(Math.max(count, 1)); // Ensure at least 1 is visible
    };

    // Initial calculation
    calculateVisibleCount();

    // Only set up resize observer if we're not using a fixed containerWidth
    if (!containerWidth && containerRef.current) {
      const resizeObserver = new ResizeObserver(() => {
        calculateVisibleCount();
      });

      resizeObserver.observe(containerRef.current);
      return () => resizeObserver.disconnect();
    }
  }, [maxVisible, direction, keys, colors, containerWidth]);

  const visibleLegends = keys.slice(0, visibleCount);
  const hiddenLegends = keys.slice(visibleCount);

  return (
    <div className="flex justify-center pb-2 mt-2 w-full overflow-hidden h-[40px]">
      <div
        ref={containerRef}
        className={`flex ${direction === 'horizontal' ? 'items-center gap-4' : 'flex-col gap-2'} ${className} max-w-full`}
      >
        <div
          ref={itemsContainerRef}
          className={`flex ${direction === 'horizontal' ? 'items-center gap-4' : 'flex-col gap-2'} flex-nowrap`}
        >
          {visibleLegends.map((key, index) => (
            <LegendItem
              key={key}
              keyName={key}
              color={colors[index]}
              onClick={onLegendClick}
              isSelected={selectedKeys ? selectedKeys.includes(key) : true}
              className="legend-item transition-all duration-200 hover:opacity-80"
            />
          ))}
        </div>

        {hiddenLegends.length > 0 && (
          <div ref={moreButtonRef} className="flex-shrink-0">
            <Popover>
              <PopoverTrigger asChild>
                <Button
                  variant="outline"
                  size="sm"
                  className="bg-background border-border/40 shadow-sm backdrop-blur-sm"
                >
                  +{hiddenLegends.length} more
                </Button>
              </PopoverTrigger>
              <PopoverContent className="w-auto p-2 bg-background border-border/40 shadow-xl backdrop-blur-sm">
                <div className="flex flex-col gap-2">
                  {hiddenLegends.map((key, index) => (
                    <LegendItem
                      key={key}
                      keyName={key}
                      color={colors[index + visibleCount]}
                      onClick={onLegendClick}
                      isSelected={selectedKeys ? selectedKeys.includes(key) : true}
                    />
                  ))}
                </div>
              </PopoverContent>
            </Popover>
          </div>
        )}
      </div>
    </div>
  );
};
