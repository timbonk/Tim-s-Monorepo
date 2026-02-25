import { useMemo, useCallback } from 'react';
import { useAtom, useAtomValue } from 'jotai';
import { ticketsTicketFilterAtom, selectedViewIdSyncAtom } from '@/jotai/tickets';
import { globalTicketFilterAtom } from '@/jotai/dashboard';
import { orgConfigsAtom } from '@/jotai/auth';
import { useFilters } from '../../../page.state';
import type { TicketsTableView, NumberRange, Filters } from '../../../types';
import type { CustomFieldFilterOption } from '../../../types';
import type { FilterCategory, FilterSection } from './types';
import { FILTER_SECTIONS, formatLabel } from './constants';
import { customFieldHandler } from './filterHandlers';
import useIsUserInGiga from '@/hooks/auth/useIsGigaEmployee';

export function useTicketFilterCore() {
  const [ticketFilter, setTicketFilter] = useAtom(ticketsTicketFilterAtom);
  const selectedTicketsTableViewId = useAtomValue(selectedViewIdSyncAtom);
  const globalTicketFilter = useAtomValue(globalTicketFilterAtom);
  const orgConfigs = useAtomValue(orgConfigsAtom);
  const isInGiga = useIsUserInGiga();
  const { data: filters, isLoading: isFiltersLoading } = useFilters();

  const customFieldCategories: FilterCategory[] = useMemo(() => {
    const customFields = filters?.custom_fields;
    if (!customFields) return [];
    return customFields.map((cf: CustomFieldFilterOption) => ({
      id: `custom_${cf.id}`,
      label: formatLabel(cf.name),
      filterKey: `custom_fields.${cf.id}`,
      fieldType: cf.field_type,
      handler: customFieldHandler({ cfId: cf.id, fieldType: cf.field_type }),
    }));
  }, [filters?.custom_fields]);

  const allSections = useMemo((): FilterSection[] => {
    if (customFieldCategories.length === 0) return FILTER_SECTIONS;
    return [...FILTER_SECTIONS, { label: 'CUSTOM FIELDS', categories: customFieldCategories }];
  }, [customFieldCategories]);

  const selectedView = useMemo<TicketsTableView | null>(() => {
    if (!selectedTicketsTableViewId || !orgConfigs?.tickets_table_views) return null;
    return (
      orgConfigs.tickets_table_views.find(
        (view) =>
          view.id === selectedTicketsTableViewId &&
          view.ticket_medium === globalTicketFilter.ticket_medium,
      ) || null
    );
  }, [
    selectedTicketsTableViewId,
    orgConfigs?.tickets_table_views,
    globalTicketFilter.ticket_medium,
  ]);

  const viewFilterFields = useMemo(
    () => new Set((selectedView?.filters || []).map((filter) => filter.field)),
    [selectedView],
  );

  const getOptionsForCategory = useCallback(
    (category: FilterCategory): string[] => {
      if (!filters) return [];
      return category.handler.getOptions(filters);
    },
    [filters],
  );

  const getSelectedValues = useCallback(
    (category: FilterCategory): string[] => {
      return category.handler.getSelected(ticketFilter, filters ?? ({} as Filters));
    },
    [ticketFilter, filters],
  );

  const handleToggle = useCallback(
    (category: FilterCategory, value: string) => {
      setTicketFilter((prev) => {
        if (!filters) return prev;
        const update = category.handler.toggle(prev, value, filters);
        if (Object.keys(update).length === 0) return prev;
        return { ...prev, ...update, page: 1 };
      });
    },
    [setTicketFilter, filters],
  );

  const handleSelectAll = useCallback(
    (category: FilterCategory, checked: boolean) => {
      if (!filters) return;
      const options = getOptionsForCategory(category);
      setTicketFilter((prev) => ({
        ...prev,
        ...category.handler.selectAll(prev, checked, options, filters),
        page: 1,
      }));
    },
    [getOptionsForCategory, setTicketFilter, filters],
  );

  const handleCustomFieldChange = useCallback(
    (cfId: string, values: (boolean | number | string | NumberRange)[]) => {
      setTicketFilter((prev) => {
        const customFields = { ...(prev.custom_fields || {}) };
        if (values.length === 0) {
          delete customFields[cfId];
        } else {
          customFields[cfId] = values;
        }
        return {
          ...prev,
          custom_fields: Object.keys(customFields).length > 0 ? customFields : undefined,
          page: 1,
        };
      });
    },
    [setTicketFilter],
  );

  const handleDurationChange = useCallback(
    (min: number, max: number) => {
      setTicketFilter((prev) => ({
        ...prev,
        duration_range: { min, max },
        page: 1,
      }));
    },
    [setTicketFilter],
  );

  const handleRemoveCategory = useCallback(
    (category: FilterCategory) => {
      setTicketFilter((prev) => ({
        ...prev,
        ...category.handler.clear(prev),
        page: 1,
      }));
    },
    [setTicketFilter],
  );

  return {
    ticketFilter,
    setTicketFilter,
    filters,
    isFiltersLoading,
    globalTicketFilter,
    isInGiga,
    allSections,
    viewFilterFields,
    getOptionsForCategory,
    getSelectedValues,
    handleToggle,
    handleSelectAll,
    handleCustomFieldChange,
    handleDurationChange,
    handleRemoveCategory,
  };
}
