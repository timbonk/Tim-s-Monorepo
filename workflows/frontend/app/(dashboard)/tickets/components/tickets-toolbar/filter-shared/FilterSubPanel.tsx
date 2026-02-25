import React, { useCallback } from 'react';
import { FilterCheckbox } from './FilterCheckbox';
import { FilterOptionRow } from './FilterOptionRow';
import type { FilterCategory } from './types';

interface FilterSubPanelProps {
  category: FilterCategory;
  options: string[];
  selectedValues: string[];
  onToggle: (value: string) => void;
  onSelectAll: (checked: boolean) => void;
}

export function FilterSubPanel({
  category,
  options,
  selectedValues,
  onToggle,
  onSelectAll,
}: FilterSubPanelProps) {
  const allSelected = options.length > 0 && selectedValues.length === options.length;

  const handleSelectAllClick = useCallback(() => {
    onSelectAll(!allSelected);
  }, [onSelectAll, allSelected]);

  return (
    <div className="flex flex-col gap-2 py-2">
      <div className="flex items-center h-5 px-3 py-1.5">
        <span
          className="text-[10px] font-normal leading-3 text-[#8d8d8d] uppercase font-mono tracking-wide"
          style={{ fontFeatureSettings: "'calt' 0, 'liga' 0" }}
        >
          Filter by {category.label}
        </span>
      </div>

      <div className="flex flex-col px-1">
        <button
          type="button"
          onClick={handleSelectAllClick}
          className="flex items-center gap-3 h-7 pl-1 pr-2 py-1.5 rounded-lg hover:bg-black/[0.04] w-full"
        >
          <div className="flex flex-1 items-center gap-2 min-w-0">
            <FilterCheckbox checked={allSelected} />
            <span className="text-[12px] font-medium leading-4 text-[#202020]">Select all</span>
          </div>
          <span className="text-[12px] font-normal leading-4 text-[#8d8d8d] text-right tabular-nums">
            {options.length.toLocaleString()}
          </span>
        </button>
      </div>

      <div className="flex flex-col h-1 items-center justify-center w-full">
        <div
          className="border-b border-black/[0.09] w-full"
          style={{ borderBottomWidth: '0.75px' }}
        />
      </div>

      <div className="flex flex-col gap-[6px] px-1 max-h-[300px] overflow-y-auto">
        {options.map((option) => (
          <FilterOptionRow
            key={option}
            option={option}
            filterKey={category.filterKey}
            isSelected={selectedValues.includes(option)}
            onToggle={onToggle}
          />
        ))}
      </div>
    </div>
  );
}
