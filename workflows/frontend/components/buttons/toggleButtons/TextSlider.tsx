import React from 'react';
import { cn } from '@/lib/utils';

interface TextSliderProps {
  options: string[];
  value: string;
  onChange: (value: string) => void;
  className?: string;
}

export const TextSlider = ({ options, value, onChange, className }: TextSliderProps) => {
  const [containerWidth, setContainerWidth] = React.useState<number>(0);
  const [buttonWidths, setButtonWidths] = React.useState<number[]>([]);
  const buttonsRef = React.useRef<(HTMLButtonElement | null)[]>([]);

  React.useEffect(() => {
    // Measure button widths after render
    const widths = buttonsRef.current.map((btn) => btn?.offsetWidth ?? 0);
    setButtonWidths(widths);

    // Get container width
    const totalWidth = buttonsRef.current.reduce((sum, btn) => sum + (btn?.offsetWidth ?? 0), 0);
    setContainerWidth(totalWidth);
  }, [options]);

  const selectedIndex = options.indexOf(value);
  const leftOffset = buttonWidths.slice(0, selectedIndex).reduce((sum, width) => sum + width, 0);

  return (
    <div
      className={cn(
        'relative flex h-7 items-center rounded-md border border-zinc-800 bg-background',
        className,
      )}
    >
      {/* Background slider */}
      <div
        className="absolute h-[22px] transition-all duration-200 rounded-[4px] bg-white"
        style={{
          width: buttonWidths[selectedIndex] ?? 0,
          left: leftOffset,
        }}
      />

      {/* Buttons */}
      {options.map((option, index) => (
        <button
          key={option}
          ref={(el) => {
            buttonsRef.current[index] = el;
          }}
          onClick={() => onChange(option)}
          className={cn(
            'relative px-4 h-full rounded-[4px] text-sm font-medium transition-colors',
            value === option ? 'text-black' : 'text-muted-foreground hover:text-foreground',
          )}
        >
          {option}
        </button>
      ))}
    </div>
  );
};
