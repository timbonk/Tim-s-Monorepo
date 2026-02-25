import { stringToSentenceCase } from '@/lib/strings/stringToSentenceCase';
import React from 'react';

interface LegendItemProps {
  keyName: string;
  color: string;
  onClick?: (key: string) => void;
  isSelected?: boolean;
  className?: string;
}

export const LegendItem = ({
  keyName,
  color,
  onClick,
  isSelected = true,
  className = '',
}: LegendItemProps) => {
  return (
    <div
      className={`flex items-center gap-2 legend-item ${onClick ? 'cursor-pointer' : ''} ${className}`}
      onClick={() => onClick?.(keyName)}
    >
      <div
        className={`h-2 w-2 rounded-full ${onClick ? 'transition-opacity' : ''}`}
        style={{
          backgroundColor: color,
          opacity: isSelected ? 1 : 0.3,
        }}
      />
      <span
        className={`text-sm text-muted-foreground whitespace-nowrap ${
          onClick ? 'select-none' : ''
        }`}
      >
        {stringToSentenceCase(keyName)}
      </span>
    </div>
  );
};
