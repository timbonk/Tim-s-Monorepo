import React, { useState, useCallback } from 'react';
import { X } from 'lucide-react';
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover';
import { DROPDOWN_ELEVATION_SHADOW } from '../constants';
import { FilterPanelContent } from '../filter-shared/FilterPanelContent';
import { FilterValueBadge } from '../filter-shared/FilterValueBadge';
import type { FilterCategory } from '../filter-shared/types';
import type { TicketFilter } from '@/app/(dashboard)/dashboard/types';
import type { NumberRange } from '../../../types';
import { CustomFieldType } from '@/app/(dashboard)/custom_fields/types';
import { PRESENCE_DISPLAY } from '../filter-shared/filterHandlers';

export interface FilterTokenWithPopoverProps {
  category: FilterCategory;
  values: string[];
  ticketFilter: TicketFilter;
  getOptionsForCategory: (category: FilterCategory) => string[];
  getSelectedValues: (category: FilterCategory) => string[];
  onToggle: (category: FilterCategory, value: string) => void;
  onSelectAll: (category: FilterCategory, checked: boolean) => void;
  onCustomFieldChange: (cfId: string, values: (boolean | number | string | NumberRange)[]) => void;
  onDurationChange: (min: number, max: number) => void;
  onRemove: (category: FilterCategory) => void;
}

export const FilterTokenWithPopover: React.FC<FilterTokenWithPopoverProps> = ({
  category,
  values,
  ticketFilter,
  getOptionsForCategory,
  getSelectedValues,
  onToggle,
  onSelectAll,
  onCustomFieldChange,
  onDurationChange,
  onRemove,
}) => {
  const [open, setOpen] = useState(false);

  const handleToggle = useCallback(
    (value: string) => onToggle(category, value),
    [onToggle, category],
  );

  const handleSelectAll = useCallback(
    (checked: boolean) => onSelectAll(category, checked),
    [onSelectAll, category],
  );

  const handleRemove = useCallback(() => onRemove(category), [onRemove, category]);

  const options = getOptionsForCategory(category);
  const selectedValues = getSelectedValues(category);

  const displayValue = values.length === 1 ? values[0] : `${values.length} selected`;

  const isPresenceOnly = values.length === 1 && values[0] === PRESENCE_DISPLAY;

  const isRangeValue =
    category.filterKey === 'duration_range' ||
    (category.fieldType === CustomFieldType.NUMBER &&
      values.length === 1 &&
      values[0].includes(' and '));

  const connector = isPresenceOnly ? null : isRangeValue ? 'between' : 'is';

  return (
    <div className="flex items-center h-7 bg-[#fcfcfc] border border-black/[0.09] rounded-lg overflow-hidden">
      <div className="flex items-center gap-1.5 h-full pl-2.5 pr-2 border-r border-[#e8e8e8]">
        <span className="text-xs font-medium leading-4 text-[#202020] whitespace-nowrap">
          {category.label}
        </span>
      </div>

      {connector && (
        <div className="flex items-center justify-center h-full px-2 border-r border-[#e8e8e8]">
          <span className="text-xs font-normal leading-4 text-[#838383] whitespace-nowrap">
            {connector}
          </span>
        </div>
      )}

      <Popover open={open} onOpenChange={setOpen}>
        <PopoverTrigger asChild>
          <button
            type="button"
            className="flex items-center justify-center h-full px-2 border-r border-[#e8e8e8] cursor-pointer hover:bg-black/[0.04] transition-colors"
          >
            <TokenValue value={displayValue} filterKey={category.filterKey} count={values.length} />
          </button>
        </PopoverTrigger>
        <PopoverContent
          className="p-0 border-0 bg-[#fcfcfc] rounded-lg"
          style={{ boxShadow: DROPDOWN_ELEVATION_SHADOW, width: 260 }}
          align="start"
          sideOffset={6}
          onOpenAutoFocus={(e) => e.preventDefault()}
          onCloseAutoFocus={(e) => e.preventDefault()}
        >
          <FilterPanelContent
            category={category}
            ticketFilter={ticketFilter}
            options={options}
            selectedValues={selectedValues}
            onToggle={handleToggle}
            onSelectAll={handleSelectAll}
            onCustomFieldChange={onCustomFieldChange}
            onDurationChange={onDurationChange}
          />
        </PopoverContent>
      </Popover>

      <button
        type="button"
        onClick={handleRemove}
        className="flex items-center h-full pl-1.5 pr-2 cursor-pointer hover:bg-black/[0.04] transition-colors"
      >
        <X className="size-3 text-[#838383]" strokeWidth={1.5} />
      </button>
    </div>
  );
};

const TokenValue: React.FC<{ value: string; filterKey: string; count: number }> = ({
  value,
  filterKey,
  count,
}) => {
  if (count > 1) {
    return (
      <span
        title={value}
        className="inline-block h-[18px] px-1 rounded bg-black/[0.06] text-xs font-medium leading-[18px] text-[#202020] max-w-[160px] truncate"
      >
        {value}
      </span>
    );
  }

  return <FilterValueBadge value={value} filterKey={filterKey} />;
};
