'use client';

import React from 'react';
import { cn } from '@/lib/utils';
import { ToolbarSearch } from './ToolbarSearch';
import { TicketSetsDropdown } from './ticket-sets-dropdown';
import { TimePeriodSelector } from './time-period-selector';
import { XtdDropdown, type XtdPeriod } from './xtd-dropdown';
import { InterfacesDropdown } from './interfaces-dropdown';
import { FilterMenuDropdown } from './filter-menu';
import { FilterTokenBar } from './filter-tokens';
import { useToolbarSearch } from './hooks/useToolbarSearch';
import { useTimePeriod, DEFAULT_TIME_PERIODS } from './hooks/useTimePeriod';

export interface TicketsToolbarProps {
  className?: string;
}

export const TicketsToolbar: React.FC<TicketsToolbarProps> = ({ className }) => {
  const { searchValue, handleSearchChange } = useToolbarSearch();
  const {
    selectedPeriod,
    xtdOpen,
    setXtdOpen,
    customStartDate,
    customEndDate,
    handlePeriodSelect,
    handleXtdPeriodSelect,
    handleCustomApply,
    handleXtdClose,
  } = useTimePeriod();

  return (
    <div className={cn('flex flex-col w-full', className)}>
      <div className="flex h-12 items-center gap-2 w-full p-2 border-b border-b-black/[0.09]">
        <TicketSetsDropdown />

        <ToolbarSearch value={searchValue} onChange={handleSearchChange} />

        <TimePeriodSelector
          options={DEFAULT_TIME_PERIODS}
          selectedValue={selectedPeriod}
          onSelect={handlePeriodSelect}
          xtdOpen={xtdOpen}
          onXtdOpenChange={setXtdOpen}
          xtdContent={
            <XtdDropdown
              selectedPeriod={
                (['mtd', 'qtd', 'ytd', 'custom'] as const).includes(selectedPeriod as XtdPeriod)
                  ? (selectedPeriod as XtdPeriod)
                  : undefined
              }
              onSelectPeriod={handleXtdPeriodSelect}
              onCustomApply={handleCustomApply}
              onClose={handleXtdClose}
              customStartDate={customStartDate}
              customEndDate={customEndDate}
            />
          }
        />

        <InterfacesDropdown />

        <FilterMenuDropdown />
      </div>

      <FilterTokenBar />
    </div>
  );
};
