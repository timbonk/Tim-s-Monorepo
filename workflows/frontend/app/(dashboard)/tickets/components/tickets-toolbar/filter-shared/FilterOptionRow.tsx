import React, { useCallback } from 'react';
import { cn } from '@/lib/utils';
import { FilterCheckbox } from './FilterCheckbox';
import { FilterValueBadge } from './FilterValueBadge';

interface FilterOptionRowProps {
  option: string;
  filterKey: string;
  isSelected: boolean;
  onToggle: (value: string) => void;
}

export const FilterOptionRow = React.memo(function FilterOptionRow({
  option,
  filterKey,
  isSelected,
  onToggle,
}: FilterOptionRowProps) {
  const handleClick = useCallback(() => {
    onToggle(option);
  }, [onToggle, option]);

  return (
    <button
      type="button"
      onClick={handleClick}
      className={cn(
        'flex items-center gap-3 h-7 pl-1 pr-2 py-1.5 rounded-lg w-full',
        isSelected ? 'bg-black/[0.06]' : 'hover:bg-black/[0.04]',
      )}
    >
      <div className="flex flex-1 items-center gap-2 min-w-0">
        <FilterCheckbox checked={isSelected} />
        <FilterValueBadge value={option} filterKey={filterKey} />
      </div>
    </button>
  );
});
