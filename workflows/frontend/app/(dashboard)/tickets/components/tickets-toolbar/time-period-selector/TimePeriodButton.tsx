import React, { useCallback } from 'react';
import { ChevronsUpDown } from 'lucide-react';
import { cn } from '@/lib/utils';
import { TOOLBAR_ELEVATION_SHADOW } from '../constants';
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover';

export interface TimePeriodOption {
  label: string;
  value: string;
  hasChevron?: boolean;
}

interface TimePeriodButtonProps {
  option: TimePeriodOption;
  isActive: boolean;
  onSelect?: (value: string) => void;
  xtdOpen?: boolean;
  onXtdOpenChange?: (open: boolean) => void;
  xtdContent?: React.ReactNode;
}

export const TimePeriodButton = React.memo(function TimePeriodButton({
  option,
  isActive,
  onSelect,
  xtdOpen,
  onXtdOpenChange,
  xtdContent,
}: TimePeriodButtonProps) {
  const handleClick = useCallback(() => onSelect?.(option.value), [onSelect, option.value]);

  const buttonClasses = cn(
    'flex items-center justify-center rounded-md shrink-0 text-xs text-center leading-6 h-6 transition-colors',
    isActive
      ? 'font-medium text-[#202020] bg-[#fcfcfc]'
      : 'font-normal text-[#646464] hover:text-[#202020]',
    option.hasChevron ? 'gap-1.5 pl-2 pr-1.5' : 'px-2',
  );

  const buttonStyle = isActive ? { boxShadow: TOOLBAR_ELEVATION_SHADOW } : undefined;

  const buttonContent = (
    <>
      <span className="relative whitespace-nowrap">
        <span className="invisible font-medium">{option.label}</span>
        <span className="absolute inset-0 flex items-center justify-center">{option.label}</span>
      </span>
      {option.hasChevron && <ChevronsUpDown className="size-3 shrink-0 text-[#6B7280]" />}
    </>
  );

  if (option.hasChevron && xtdContent) {
    return (
      <Popover open={xtdOpen} onOpenChange={onXtdOpenChange}>
        <PopoverTrigger asChild>
          <button type="button" className={buttonClasses} style={buttonStyle}>
            {buttonContent}
          </button>
        </PopoverTrigger>
        <PopoverContent
          className="w-auto p-0 border-none bg-transparent shadow-none"
          align="start"
          sideOffset={6}
        >
          {xtdContent}
        </PopoverContent>
      </Popover>
    );
  }

  return (
    <button type="button" onClick={handleClick} className={buttonClasses} style={buttonStyle}>
      {buttonContent}
    </button>
  );
});
