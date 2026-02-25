import React, { useCallback } from 'react';
import CheckIcon from '@/app/components/icons/nucleo/outline/check';
import { cn } from '@/lib/utils';

type IconComponent = React.ComponentType<{
  className?: string;
  width?: number | string;
  height?: number | string;
}>;

export interface InterfaceOption {
  value: string;
  label: string;
  icon: IconComponent;
}

interface InterfaceOptionRowProps {
  option: InterfaceOption;
  isSelected: boolean;
  onSelect: (value: string) => void;
}

export const InterfaceOptionRow = React.memo(function InterfaceOptionRow({
  option,
  isSelected,
  onSelect,
}: InterfaceOptionRowProps) {
  const handleClick = useCallback(() => onSelect(option.value), [onSelect, option.value]);
  const Icon = option.icon;

  return (
    <button
      type="button"
      onClick={handleClick}
      className={cn(
        'w-full flex items-center h-7 gap-3 pl-1 pr-2 py-1.5 rounded-lg cursor-pointer text-left hover:bg-black/[0.06] dark:hover:bg-white/[0.06]',
        isSelected && 'bg-black/[0.06] dark:bg-white/[0.06]',
      )}
    >
      <div className="flex flex-1 items-center gap-2 min-w-0">
        <div className="flex items-center justify-center size-5 rounded-md shrink-0">
          <Icon className="size-3 text-[#202020]" width={12} height={12} />
        </div>
        <span className="text-[12px] font-medium leading-4 text-[#202020]">{option.label}</span>
      </div>
      {isSelected && <CheckIcon className="size-3 shrink-0" width={12} height={12} />}
    </button>
  );
});
