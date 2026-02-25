import React from 'react';
import { LucideIcon } from 'lucide-react';
import { cn } from '@/lib/utils';

export interface SelectionBoxOptionProps {
  icon: LucideIcon;
  label: string;
  value: string;
  isSelected: boolean;
  onClick: () => void;
  disabled?: boolean;
}

const SelectionBoxOption: React.FC<SelectionBoxOptionProps> = ({
  icon: Icon,
  label,
  isSelected,
  onClick,
  disabled,
}) => (
  <button
    type="button"
    disabled={disabled}
    onClick={onClick}
    className={cn(
      'border p-3 flex flex-col items-center justify-center space-y-2 cursor-pointer hover:bg-hover transition-colors w-20 h-20 rounded-md',
      isSelected && 'ring-2 ring-secondary bg-hover border-secondary',
      disabled && 'opacity-50 cursor-not-allowed',
    )}
  >
    {Icon && <Icon className="w-6 h-6 flex-shrink-0" />}
    <span className="text-xs truncate max-w-full" title={label}>
      {label}
    </span>
  </button>
);

export default SelectionBoxOption;
