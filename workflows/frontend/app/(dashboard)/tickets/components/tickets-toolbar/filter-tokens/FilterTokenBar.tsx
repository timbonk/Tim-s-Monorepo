'use client';

import React, { useMemo, useCallback, useEffect } from 'react';
import { useAtom } from 'jotai';
import { resetTicketsFilterAtom } from '@/jotai/tickets';
import { TOOLBAR_ELEVATION_SHADOW } from '../constants';
import { useTicketFilterCore } from '../filter-shared/useTicketFilterCore';
import { TicketMedium } from '../../../types';
import { FilterTokenWithPopover } from './FilterTokenWithPopover';
import type { FilterCategory } from '../filter-shared/types';

export const FilterTokenBar: React.FC = () => {
  const {
    ticketFilter,
    allSections,
    viewFilterFields,
    globalTicketFilter,
    isInGiga,
    getOptionsForCategory,
    getSelectedValues,
    handleToggle,
    handleSelectAll,
    handleCustomFieldChange,
    handleDurationChange,
    handleRemoveCategory,
  } = useTicketFilterCore();

  const [_, resetFilters] = useAtom(resetTicketsFilterAtom);

  const handleClearAll = useCallback(() => resetFilters(), [resetFilters]);

  const activeCategoryTokens = useMemo(() => {
    const result: { category: FilterCategory; values: string[] }[] = [];
    for (const section of allSections) {
      for (const category of section.categories) {
        if (
          !category.filterKey.startsWith('custom_fields.') &&
          viewFilterFields.has(category.filterKey)
        ) {
          continue;
        }
        if (
          category.filterKey === 'is_outbound' &&
          globalTicketFilter.ticket_medium !== TicketMedium.VOICE
        ) {
          continue;
        }
        if (category.filterKey === 'hallucination_severity' && !isInGiga) {
          continue;
        }

        const values = getSelectedValues(category);
        if (values.length > 0) {
          result.push({ category, values });
        }
      }
    }
    return result;
  }, [
    allSections,
    getSelectedValues,
    viewFilterFields,
    globalTicketFilter.ticket_medium,
    isInGiga,
  ]);

  useEffect(() => {
    if (activeCategoryTokens.length === 0) return;

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        const target = e.target as HTMLElement;
        const isInInput =
          target.tagName === 'INPUT' ||
          target.tagName === 'TEXTAREA' ||
          target.tagName === 'SELECT' ||
          target.isContentEditable;
        const isPopoverOpen =
          document.querySelector('[data-radix-popper-content-wrapper]') !== null;
        if (!isInInput && !isPopoverOpen) {
          e.preventDefault();
          handleClearAll();
        }
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [activeCategoryTokens.length, handleClearAll]);

  if (activeCategoryTokens.length === 0) return null;

  return (
    <div
      className="flex gap-2 items-start p-2 border-b border-b-black/[0.09]"
      style={{ borderBottomWidth: '0.75px' }}
    >
      <div className="flex flex-1 items-start gap-2 min-h-[1px] min-w-0">
        <div className="flex flex-wrap gap-1 items-start min-w-0">
          {activeCategoryTokens.map(({ category, values }) => (
            <FilterTokenWithPopover
              key={category.filterKey}
              category={category}
              values={values}
              ticketFilter={ticketFilter}
              getOptionsForCategory={getOptionsForCategory}
              getSelectedValues={getSelectedValues}
              onToggle={handleToggle}
              onSelectAll={handleSelectAll}
              onCustomFieldChange={handleCustomFieldChange}
              onDurationChange={handleDurationChange}
              onRemove={handleRemoveCategory}
            />
          ))}
        </div>
      </div>

      <div className="flex flex-col items-center justify-center h-7 shrink-0">
        <button
          type="button"
          onClick={handleClearAll}
          className="flex items-center gap-2 h-6 bg-[#fcfcfc] pl-1.5 pr-1 py-1.5 rounded-md shrink-0 overflow-hidden cursor-pointer hover:bg-[#f5f5f5] transition-colors"
          style={{ boxShadow: TOOLBAR_ELEVATION_SHADOW }}
        >
          <span className="text-[13px] font-medium leading-4 text-[#202020]">Clear</span>
          <span className="flex flex-col items-center justify-center min-w-[16px] h-4 px-1 rounded bg-black/[0.06] border border-black/[0.06]">
            <span className="text-[10px] font-normal leading-4 text-[#646464] font-mono text-center">
              Esc
            </span>
          </span>
        </button>
      </div>
    </div>
  );
};
