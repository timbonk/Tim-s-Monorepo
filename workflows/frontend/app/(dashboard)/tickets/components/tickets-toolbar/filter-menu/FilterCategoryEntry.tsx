import { useCallback } from 'react';
import { CustomFieldType } from '@/app/(dashboard)/custom_fields/types';
import type { NumberRange } from '../../../types';
import type { TicketFilter } from '@/app/(dashboard)/dashboard/types';
import { FilterCategoryItem } from './FilterCategoryItem';
import { FilterPanelContent } from '../filter-shared/FilterPanelContent';
import type { FilterCategory } from '../filter-shared/types';

interface FilterCategoryEntryProps {
  category: FilterCategory;
  ticketFilter: TicketFilter;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  getOptionsForCategory: (category: FilterCategory) => string[];
  getSelectedValues: (category: FilterCategory) => string[];
  onToggle: (category: FilterCategory, value: string) => void;
  onSelectAll: (category: FilterCategory, checked: boolean) => void;
  onCustomFieldChange: (cfId: string, values: (boolean | number | string | NumberRange)[]) => void;
  onDurationChange: (min: number, max: number) => void;
}

function getBadgeCount(
  category: FilterCategory,
  ticketFilter: TicketFilter,
  selectedValues: string[],
): number {
  if (category.filterKey === 'duration_range') {
    return ticketFilter.duration_range.min !== 0 || ticketFilter.duration_range.max !== 0 ? 1 : 0;
  }
  if (category.filterKey.startsWith('custom_fields.')) {
    const cfId = category.filterKey.replace('custom_fields.', '');
    const cfValues = ticketFilter.custom_fields?.[cfId] || [];
    return cfValues.length > 0 ? 1 : 0;
  }
  return selectedValues.length;
}

function getSubPanelWidth(category: FilterCategory): number {
  if (category.filterKey === 'duration_range') return 220;
  if (
    category.filterKey.startsWith('custom_fields.') &&
    category.fieldType &&
    [CustomFieldType.STRING, CustomFieldType.NUMBER, CustomFieldType.OBJECT].includes(
      category.fieldType,
    )
  ) {
    return 240;
  }
  return 260;
}

export function FilterCategoryEntry({
  category,
  ticketFilter,
  open,
  onOpenChange,
  getOptionsForCategory,
  getSelectedValues,
  onToggle,
  onSelectAll,
  onCustomFieldChange,
  onDurationChange,
}: FilterCategoryEntryProps) {
  const handleToggle = useCallback(
    (value: string) => onToggle(category, value),
    [onToggle, category],
  );

  const handleSelectAll = useCallback(
    (checked: boolean) => onSelectAll(category, checked),
    [onSelectAll, category],
  );

  const options = getOptionsForCategory(category);
  const selectedValues = getSelectedValues(category);

  return (
    <FilterCategoryItem
      category={category}
      badgeCount={getBadgeCount(category, ticketFilter, selectedValues)}
      subPanelWidth={getSubPanelWidth(category)}
      open={open}
      onOpenChange={onOpenChange}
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
    </FilterCategoryItem>
  );
}
