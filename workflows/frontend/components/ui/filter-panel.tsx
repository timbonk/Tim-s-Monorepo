import React from 'react';
import { Button } from '@/components/ui/button';
import { FilterIcon, X } from 'lucide-react';
import * as Popover from '@radix-ui/react-popover';
import { Icon } from '../typography/brand';

interface FilterPanelProps {
  children: React.ReactNode;
  activeFilterCount: number;
  resetTicketFilter?: () => void;
}

export const FilterPanel = ({
  children,
  activeFilterCount,
  resetTicketFilter,
}: FilterPanelProps) => {
  const [open, setOpen] = React.useState(false);

  return (
    <Popover.Root open={open} onOpenChange={setOpen}>
      <Popover.Trigger asChild>
        <Button variant="none" className="p-2 rounded-full relative">
          <Icon icon={<FilterIcon />} size="xl" />
          {activeFilterCount > 0 && (
            <div className="absolute -bottom-[1px] -right-1 text-primary-foreground text-[8px] rounded-full min-w-[18px] h-[18px] flex items-center justify-center px-1">
              +{activeFilterCount}
            </div>
          )}
        </Button>
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content
          className="z-50 w-[260px] rounded-md border bg-background-secondary p-4 text-popover-foreground shadow-md outline-none data-[state=open]:animate-in data-[state=closed]:animate-out data-[state=closed]:fade-out-0 data-[state=open]:fade-in-0 data-[state=closed]:zoom-out-95 data-[state=open]:zoom-in-95 data-[side=bottom]:slide-in-from-top-2 data-[side=left]:slide-in-from-right-2 data-[side=right]:slide-in-from-left-2 data-[side=top]:slide-in-from-bottom-2"
          sideOffset={4}
          align="end"
        >
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-sm font-medium my-2">Filters</h3>
            {resetTicketFilter && activeFilterCount > 0 && (
              <Button
                variant="ghost"
                className="ml-auto mr-1"
                onClick={resetTicketFilter}
                size="sm"
              >
                Clear all
              </Button>
            )}

            <Popover.Close asChild>
              <Button variant="ghost" size="icon" className="h-6 w-6 p-0">
                <X className="h-4 w-4" />
              </Button>
            </Popover.Close>
          </div>
          <div className="max-h-[calc(100vh-200px)] overflow-y-auto pr-1">{children}</div>
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
};
