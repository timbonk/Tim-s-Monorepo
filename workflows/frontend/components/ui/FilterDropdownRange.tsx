import React from 'react';
import { Button } from '@/components/ui/button';
import {
  DropdownMenu,
  DropdownMenuTrigger,
  DropdownMenuContent,
  DropdownMenuRadioItem,
} from '@/components/ui/dropdown-menu';
import { ChevronDown, X } from 'lucide-react';
import { Skeleton } from '@/components/ui/skeleton';
import * as DropdownMenuPrimitive from '@radix-ui/react-dropdown-menu';
import { DropdownSkeleton } from './dropdown-skeleton';
import { BodySmall } from '../typography/brand';

interface FilterDropdownRangeProps {
  label: string;
  options: { key: string; value: number; label: string }[];
  selectedMin?: number;
  selectedMax?: number;
  onOptionSelect: (min: number, max: number) => void;
  openDropdown: string | null;
  handleDropdownOpen: (dropdownName: string) => void;
  handleDropdownClose: () => void;
  loading: boolean;
  triggerClassName?: string;
}

const FilterDropdownRange: React.FC<FilterDropdownRangeProps> = ({
  label,
  options = [],
  selectedMin,
  selectedMax,
  onOptionSelect,
  openDropdown,
  handleDropdownOpen,
  handleDropdownClose,
  loading,
  triggerClassName,
}) => {
  const defaultMax = options[options.length - 1]?.value;
  const [tempMin, setTempMin] = React.useState<number>(selectedMin || 0);
  const [tempMax, setTempMax] = React.useState<number>(
    selectedMax || options[options?.length - 1].value,
  );

  // Update temp values when selected values change
  React.useEffect(() => {
    setTempMin(selectedMin || 0);
    setTempMax(selectedMax || defaultMax);
  }, [selectedMin, selectedMax, defaultMax]);

  // Update temp values when dropdown opens
  React.useEffect(() => {
    if (openDropdown === label) {
      setTempMin(selectedMin || 0);
      setTempMax(selectedMax || defaultMax);
    }
  }, [openDropdown, label, selectedMin, selectedMax, defaultMax]);

  const getMinDisplay = () => {
    if (tempMin === undefined) return '0 minutes';
    return options.find((opt) => opt.value === tempMin)?.label || '0 minutes';
  };

  const getMaxDisplay = () => {
    if (tempMax === undefined) return options[options.length - 1]?.label;
    return (
      options.find((opt) => opt.value === tempMax)?.label || options[options.length - 1]?.label
    );
  };

  const getButtonLabel = () => {
    if (!selectedMin && !selectedMax) return label;
    if (selectedMax === Infinity) return label;
    const minLabel = options.find((opt) => opt.value === selectedMin)?.label;
    const maxLabel = options.find((opt) => opt.value === selectedMax)?.label || 'Infinity';
    return `${minLabel} - ${maxLabel}`;
  };

  const showClearButton = () => {
    if (!selectedMin && !selectedMax) return false;
    if (selectedMin === 0 && (!selectedMax || selectedMax === 0 || selectedMax === Infinity))
      return false;
    return true;
  };

  const clearSelection = (e: React.MouseEvent) => {
    e.stopPropagation();
    e.preventDefault();
    onOptionSelect(0, 0);
    handleDropdownClose();
  };

  const handleApply = () => {
    const updatedMax = tempMax === Infinity ? options[options?.length - 1].value : tempMax;

    onOptionSelect(tempMin, updatedMax);
    handleDropdownClose();
  };

  const handleCancel = () => {
    setTempMin(selectedMin || 0);
    setTempMax(selectedMax || defaultMax);
    handleDropdownClose();
  };

  const isInvalidRange = tempMax < tempMin;

  return (
    <DropdownMenu
      modal={false}
      open={openDropdown === label}
      onOpenChange={(open) => (open ? handleDropdownOpen(label) : handleDropdownClose())}
    >
      <DropdownMenuTrigger asChild>
        <Button
          variant="outline"
          className={`flex items-center justify-between gap-2 rounded-md h-8 ${triggerClassName || ''}`}
          size="sm"
        >
          <BodySmall className="truncate">{getButtonLabel()}</BodySmall>
          <div className="flex items-center gap-2">
            {showClearButton() && (
              <span
                onClick={clearSelection}
                className="p-1.5 hover:bg-accent hover:bg-opacity-100 dark:hover:bg-accent rounded-md transition-colors duration-150"
              >
                <X className="h-3 w-3" />
              </span>
            )}
            <ChevronDown
              className={`h-4 w-4 transition-transform duration-200 ${openDropdown === label ? 'rotate-180' : ''}`}
            />
          </div>
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuPrimitive.Portal>
        <DropdownMenuContent
          className="w-[280px] p-3 rounded-md"
          sideOffset={6}
          align="end"
          alignOffset={0}
        >
          {loading ? (
            <DropdownSkeleton />
          ) : (
            <div className="space-y-4">
              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-1">
                  <BodySmall className="px-2">Minimum</BodySmall>
                  <DropdownMenu>
                    <DropdownMenuTrigger asChild>
                      <Button
                        variant="outline"
                        className="w-full justify-between rounded-md"
                        size="sm"
                      >
                        <BodySmall>{getMinDisplay()}</BodySmall>
                        <ChevronDown className="h-4 w-4" />
                      </Button>
                    </DropdownMenuTrigger>
                    <DropdownMenuContent className="w-[130px]">
                      {options.map((option) => (
                        <DropdownMenuRadioItem
                          key={option.key}
                          value={option.key}
                          onClick={() => setTempMin(option.value)}
                        >
                          <BodySmall>{option.label}</BodySmall>
                        </DropdownMenuRadioItem>
                      ))}
                    </DropdownMenuContent>
                  </DropdownMenu>
                </div>
                <div className="space-y-1">
                  <BodySmall className="px-2">Maximum</BodySmall>
                  <DropdownMenu>
                    <DropdownMenuTrigger asChild>
                      <Button
                        variant="outline"
                        className="w-full justify-between rounded-md"
                        size="sm"
                      >
                        <BodySmall>{getMaxDisplay()}</BodySmall>
                        <ChevronDown className="h-4 w-4" />
                      </Button>
                    </DropdownMenuTrigger>
                    <DropdownMenuContent className="w-[130px]">
                      {options.map((option) => (
                        <DropdownMenuRadioItem
                          key={option.key}
                          value={option.key}
                          onClick={() => setTempMax(option.value)}
                        >
                          <BodySmall>{option.label}</BodySmall>
                        </DropdownMenuRadioItem>
                      ))}
                    </DropdownMenuContent>
                  </DropdownMenu>
                </div>
              </div>
              <div className="flex justify-end gap-2 pt-2 border-t">
                <Button variant="outline" size="sm" onClick={handleCancel} className="rounded-md">
                  Cancel
                </Button>
                <Button
                  size="sm"
                  onClick={handleApply}
                  className="rounded-md"
                  disabled={isInvalidRange}
                >
                  Apply
                </Button>
              </div>
            </div>
          )}
        </DropdownMenuContent>
      </DropdownMenuPrimitive.Portal>
    </DropdownMenu>
  );
};

export default FilterDropdownRange;
