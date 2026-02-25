import { CustomFieldType } from '@/app/(dashboard)/custom_fields/types';
import { CustomFieldFilterMode, type NumberRange } from '../../../types';
import type { TicketFilter } from '@/app/(dashboard)/dashboard/types';
import { durationMinutesList } from '@/app/lists/duration_minutes_list';
import { durationHoursList } from '@/app/lists/duration_hours_list';
import { FilterSubPanel } from './FilterSubPanel';
import { DurationSubPanel } from './DurationSubPanel';
import { StringFieldSubPanel } from './StringFieldSubPanel';
import { NumberFieldSubPanel } from './NumberFieldSubPanel';
import { ObjectFieldSubPanel } from './ObjectFieldSubPanel';
import type { FilterCategory } from './types';

interface FilterPanelContentProps {
  category: FilterCategory;
  ticketFilter: TicketFilter;
  options: string[];
  selectedValues: string[];
  onToggle: (value: string) => void;
  onSelectAll: (checked: boolean) => void;
  onCustomFieldChange: (cfId: string, values: (boolean | number | string | NumberRange)[]) => void;
  onDurationChange: (min: number, max: number) => void;
}

export function FilterPanelContent({
  category,
  ticketFilter,
  options,
  selectedValues,
  onToggle,
  onSelectAll,
  onCustomFieldChange,
  onDurationChange,
}: FilterPanelContentProps) {
  if (category.filterKey === 'duration_range') {
    const durationOptions =
      ticketFilter.ticket_medium === 'email' ? durationHoursList : durationMinutesList;
    return (
      <DurationSubPanel
        options={durationOptions}
        selectedMin={ticketFilter.duration_range.min}
        selectedMax={ticketFilter.duration_range.max}
        onChange={onDurationChange}
      />
    );
  }

  const cfId = category.filterKey.startsWith('custom_fields.')
    ? category.filterKey.replace('custom_fields.', '')
    : '';

  if (cfId && category.fieldType) {
    const cfValues = ticketFilter.custom_fields?.[cfId] || [];

    if (category.fieldType === CustomFieldType.STRING) {
      const hasPresence = cfValues.includes(CustomFieldFilterMode.PRESENCE);
      const textValue =
        (cfValues as string[]).find((v: string) => v !== CustomFieldFilterMode.PRESENCE) || '';
      return (
        <StringFieldSubPanel
          label={category.label}
          hasPresence={hasPresence}
          textValue={textValue}
          onChange={(vals) => onCustomFieldChange(cfId, vals)}
        />
      );
    }

    if (category.fieldType === CustomFieldType.NUMBER) {
      const hasPresence = cfValues.some((v: unknown) => v === CustomFieldFilterMode.PRESENCE);
      const range = cfValues.find(
        (v: unknown): v is NumberRange =>
          typeof v === 'object' && v !== null && !Array.isArray(v) && ('gte' in v || 'lte' in v),
      );
      const minVal = String(range?.gte ?? '');
      const maxVal = String(range?.lte ?? '');
      return (
        <NumberFieldSubPanel
          label={category.label}
          hasPresence={hasPresence}
          minVal={minVal}
          maxVal={maxVal}
          onChange={(vals) => onCustomFieldChange(cfId, vals)}
        />
      );
    }

    if (category.fieldType === CustomFieldType.OBJECT) {
      const hasPresence = (cfValues as string[]).includes(CustomFieldFilterMode.PRESENCE);
      return (
        <ObjectFieldSubPanel
          label={category.label}
          hasPresence={hasPresence}
          onChange={(vals) => onCustomFieldChange(cfId, vals)}
        />
      );
    }
  }

  return (
    <FilterSubPanel
      category={category}
      options={options}
      selectedValues={selectedValues}
      onToggle={onToggle}
      onSelectAll={onSelectAll}
    />
  );
}
