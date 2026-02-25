'use client';

import React from 'react';
import { cn } from '@/lib/utils';
import { TimePeriodButton, type TimePeriodOption } from './TimePeriodButton';

export type { TimePeriodOption };

export interface TimePeriodSelectorProps {
  options: TimePeriodOption[];
  selectedValue: string;
  onSelect?: (value: string) => void;
  className?: string;
  xtdOpen?: boolean;
  onXtdOpenChange?: (open: boolean) => void;
  xtdContent?: React.ReactNode;
}

const XTD_SUB_VALUES = new Set(['mtd', 'qtd', 'ytd', 'custom']);

const XTD_LABELS: Record<string, string> = {
  mtd: 'MTD',
  qtd: 'QTD',
  ytd: 'YTD',
};

export const TimePeriodSelector: React.FC<TimePeriodSelectorProps> = ({
  options,
  selectedValue,
  onSelect,
  className,
  xtdOpen,
  onXtdOpenChange,
  xtdContent,
}) => {
  const effectiveSelectedValue = XTD_SUB_VALUES.has(selectedValue) ? 'xtd' : selectedValue;
  const xtdLabel = XTD_LABELS[selectedValue];

  return (
    <div
      className={cn(
        'flex items-center gap-2 h-8 p-1 rounded-[10px] bg-black/[0.06] backdrop-blur-[6px] shrink-0 overflow-visible',
        className,
      )}
    >
      {options.map((option) => (
        <TimePeriodButton
          key={option.value}
          option={option.value === 'xtd' && xtdLabel ? { ...option, label: xtdLabel } : option}
          isActive={option.value === effectiveSelectedValue}
          onSelect={onSelect}
          xtdOpen={xtdOpen}
          onXtdOpenChange={onXtdOpenChange}
          xtdContent={xtdContent}
        />
      ))}
    </div>
  );
};
