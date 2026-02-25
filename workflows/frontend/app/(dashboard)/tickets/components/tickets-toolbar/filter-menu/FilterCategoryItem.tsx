import React, { useCallback, useEffect, useRef } from 'react';
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover';
import CaretRightIcon from '@/app/components/icons/nucleo/fill/caret-right';
import { DROPDOWN_ELEVATION_SHADOW } from '../constants';
import type { FilterCategory } from '../filter-shared/types';

const TEXT_STYLE = { fontFeatureSettings: "'cv09' 1, 'ss11' 1, 'calt' 0, 'liga' 0" };

interface FilterCategoryItemProps {
  category: FilterCategory;
  badgeCount: number;
  subPanelWidth?: number;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  children: React.ReactNode;
}

export function FilterCategoryItem({
  category,
  badgeCount,
  subPanelWidth = 260,
  open,
  onOpenChange,
  children,
}: FilterCategoryItemProps) {
  const hoverTriggerRef = useRef(false);
  const hoverContentRef = useRef(false);
  const closeTimerRef = useRef<ReturnType<typeof setTimeout>>();

  useEffect(() => {
    if (!open) {
      hoverTriggerRef.current = false;
      hoverContentRef.current = false;
      clearTimeout(closeTimerRef.current);
    }
  }, [open]);

  const scheduleClose = useCallback(() => {
    clearTimeout(closeTimerRef.current);
    closeTimerRef.current = setTimeout(() => {
      if (!hoverTriggerRef.current && !hoverContentRef.current) {
        onOpenChange(false);
      }
    }, 150);
  }, [onOpenChange]);

  return (
    <Popover open={open} onOpenChange={onOpenChange}>
      <PopoverTrigger asChild>
        <button
          type="button"
          className="flex items-center gap-3 h-7 px-2 py-1.5 rounded-lg cursor-pointer hover:bg-black/[0.06] data-[state=open]:bg-black/[0.06]"
          onMouseEnter={() => {
            hoverTriggerRef.current = true;
            clearTimeout(closeTimerRef.current);
            onOpenChange(true);
          }}
          onMouseLeave={() => {
            hoverTriggerRef.current = false;
            scheduleClose();
          }}
        >
          <div className="flex flex-1 items-center min-w-0">
            <span className="text-[12px] font-medium leading-4 text-[#202020]" style={TEXT_STYLE}>
              {category.label}
            </span>
          </div>
          {badgeCount > 0 && (
            <span className="bg-[#202020] text-white text-[10px] font-medium leading-none px-1 py-0.5 rounded min-w-[16px] text-center mr-1">
              {badgeCount}
            </span>
          )}
          <CaretRightIcon className="shrink-0" fill="#8d8d8d" width={8} height={8} />
        </button>
      </PopoverTrigger>
      <PopoverContent
        className="p-0 border-0 bg-[#fcfcfc]"
        style={{ boxShadow: DROPDOWN_ELEVATION_SHADOW, width: subPanelWidth }}
        side="right"
        align="start"
        sideOffset={8}
        onMouseEnter={() => {
          hoverContentRef.current = true;
          clearTimeout(closeTimerRef.current);
        }}
        onMouseLeave={() => {
          hoverContentRef.current = false;
          scheduleClose();
        }}
        onOpenAutoFocus={(e) => e.preventDefault()}
        onCloseAutoFocus={(e) => e.preventDefault()}
      >
        {children}
      </PopoverContent>
    </Popover>
  );
}
