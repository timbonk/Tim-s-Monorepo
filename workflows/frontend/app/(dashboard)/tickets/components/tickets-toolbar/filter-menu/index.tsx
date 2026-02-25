'use client';

import React, { useCallback, useEffect, useState } from 'react';
import BarsFilterIcon from '@/app/components/icons/nucleo/outline/bars-filter';
import MagnifierIcon from '@/app/components/icons/nucleo/outline/magnifier';
import { cn } from '@/lib/utils';
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover';
import { TOOLBAR_ELEVATION_SHADOW, DROPDOWN_ELEVATION_SHADOW } from '../constants';
import { useFilterState } from './useFilterState';
import { FilterCategoryEntry } from './FilterCategoryEntry';

export interface FilterMenuDropdownProps {
  className?: string;
}

export const FilterMenuDropdown: React.FC<FilterMenuDropdownProps> = ({ className }) => {
  const {
    isOpen,
    setIsOpen,
    searchQuery,
    setSearchQuery,
    filteredSections,
    ticketFilter,
    getOptionsForCategory,
    getSelectedValues,
    handleToggle,
    handleSelectAll,
    handleCustomFieldChange,
    handleDurationChange,
  } = useFilterState();

  const [activeCategoryId, setActiveCategoryId] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen) setActiveCategoryId(null);
  }, [isOpen]);

  const handleCategoryOpenChange = useCallback((categoryId: string, open: boolean) => {
    setActiveCategoryId((prev) => {
      if (open) return categoryId;
      return prev === categoryId ? null : prev;
    });
  }, []);

  return (
    <Popover open={isOpen} onOpenChange={setIsOpen}>
      <PopoverTrigger asChild>
        <button
          type="button"
          className={cn(
            'flex items-center gap-1.5 h-7 bg-[#fcfcfc] pl-1.5 pr-2 py-1.5 rounded-lg shrink-0 overflow-hidden transition-colors hover:bg-[#f5f5f5]',
            className,
          )}
          style={{ boxShadow: TOOLBAR_ELEVATION_SHADOW }}
        >
          <div className="flex items-center justify-center size-5 rounded-md">
            <BarsFilterIcon className="size-3 text-[#202020]" width={12} height={12} />
          </div>
          <span className="text-[13px] font-medium leading-4 whitespace-nowrap text-[#202020]">
            Filter
          </span>
        </button>
      </PopoverTrigger>
      <PopoverContent
        align="start"
        sideOffset={6}
        className="w-[280px] p-0 border-0 bg-[#fcfcfc] rounded-lg flex flex-col overflow-hidden"
        style={{ boxShadow: DROPDOWN_ELEVATION_SHADOW }}
      >
        {/* Search input */}
        <div className="flex flex-col gap-1 pt-2">
          <div className="flex flex-col px-1">
            <div className="flex items-center gap-3 h-7 pl-1 pr-2 py-1.5 rounded-lg w-full">
              <div className="flex flex-1 items-center gap-2 min-w-0">
                <div className="flex items-center justify-center size-5 rounded-md">
                  <MagnifierIcon width={12} height={12} stroke="#202020" />
                </div>
                <input
                  autoFocus
                  type="text"
                  placeholder="Filter..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="flex-1 bg-transparent text-[12px] font-normal leading-4 text-[#202020] placeholder:text-[#8d8d8d] outline-none min-w-0"
                  style={{ fontFeatureSettings: "'cv09' 1, 'ss11' 1, 'calt' 0, 'liga' 0" }}
                />
              </div>
            </div>
          </div>
          <div className="flex flex-col h-1 items-center justify-end w-full">
            <div
              className="border-b border-black/[0.09] w-full"
              style={{ borderBottomWidth: '0.75px' }}
            />
          </div>
        </div>

        {/* Filter list */}
        <div className="flex-1 flex flex-col gap-[6px] pt-2 pb-1 overflow-y-auto max-h-[460px]">
          {filteredSections.map((section, sectionIdx) => (
            <React.Fragment key={section.label}>
              {sectionIdx > 0 && (
                <div className="flex flex-col h-1 items-center justify-center w-full">
                  <div
                    className="border-b border-black/[0.09] w-full"
                    style={{ borderBottomWidth: '0.75px' }}
                  />
                </div>
              )}

              <div className="flex items-center h-5 px-3 py-1.5">
                <span
                  className="flex-1 text-[10px] font-normal leading-3 text-[#8d8d8d] uppercase font-mono"
                  style={{ fontFeatureSettings: "'calt' 0, 'liga' 0" }}
                >
                  {section.label}
                </span>
              </div>

              <div className="flex flex-col gap-[6px] px-1">
                {section.categories.map((category) => (
                  <FilterCategoryEntry
                    key={category.id}
                    category={category}
                    ticketFilter={ticketFilter}
                    open={activeCategoryId === category.id}
                    onOpenChange={(open) => handleCategoryOpenChange(category.id, open)}
                    getOptionsForCategory={getOptionsForCategory}
                    getSelectedValues={getSelectedValues}
                    onToggle={handleToggle}
                    onSelectAll={handleSelectAll}
                    onCustomFieldChange={handleCustomFieldChange}
                    onDurationChange={handleDurationChange}
                  />
                ))}
              </div>
            </React.Fragment>
          ))}
        </div>
      </PopoverContent>
    </Popover>
  );
};
