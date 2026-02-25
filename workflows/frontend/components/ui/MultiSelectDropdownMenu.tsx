import { Button } from '@/components/ui/button';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import { DropdownMenuCheckboxItem, DropdownMenuSeparator } from '@/components/ui/dropdown-menu';
import { ChevronDown, X, Search } from 'lucide-react';
import { Input } from '@/components/ui/input';
import React, { useCallback, useState, useEffect } from 'react';
import * as DropdownMenuPrimitive from '@radix-ui/react-dropdown-menu';
import { DropdownSkeleton } from './dropdown-skeleton';
import { BodySmall } from '../typography/brand';

interface MultiSelectOptionValue {
  value: string;
  label: string;
}

interface MultiSelectDropdownProps {
  label: string;
  options: MultiSelectOptionValue[];
  onChange: (selectedValues: string[]) => void;
  selectedValues: string[];
  forceOpen?: boolean;
  isLoading?: boolean;
}

export const MultiSelectDropdown: React.FC<MultiSelectDropdownProps> = ({
  options,
  onChange,
  label,
  selectedValues,
  forceOpen,
  isLoading,
}) => {
  const [selectAll, setSelectAll] = React.useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [isOpen, setIsOpen] = useState(false);
  const [isFocused, setIsFocused] = useState(false);

  // Reset search when dropdown closes
  useEffect(() => {
    if (!isOpen) {
      setSearchQuery('');
      setIsFocused(false);
    }
  }, [isOpen]);

  const handleToggleItem = useCallback(
    (toggledValue: string) => {
      const newSelectedValues = selectedValues.includes(toggledValue)
        ? selectedValues.filter((value) => value !== toggledValue)
        : [...selectedValues, toggledValue];
      onChange(newSelectedValues);
      setSelectAll(newSelectedValues.length === options.length);
    },
    [onChange, options.length, selectedValues],
  );

  const getDisplayLabel = () => {
    if (selectedValues.length === 0) return label;
    if (selectedValues.length === 1) {
      const text = options.find((opt) => opt.value === selectedValues[0])?.label || '';
      return text.length > 20 ? text.slice(0, 20) + '...' : text;
    }
    const firstOption = options.find((opt) => opt.value === selectedValues[0])?.label || '';
    return `${firstOption.length > 15 ? firstOption.slice(0, 15) + '...' : firstOption} +${selectedValues.length - 1}`;
  };

  const filteredOptions = options.filter((option) =>
    option.label.toLowerCase().includes(searchQuery.toLowerCase()),
  );

  const selectedItems = filteredOptions.filter((opt) => selectedValues.includes(opt.value));
  const unselectedFilteredOptions = filteredOptions.filter(
    (opt) => !selectedValues.includes(opt.value),
  );

  const clearSelection = (e: React.MouseEvent) => {
    e.stopPropagation();
    e.preventDefault();
    onChange([]);
    setSelectAll(false);
    setIsOpen(false);
  };

  const renderOption = (option: MultiSelectOptionValue) => (
    <DropdownMenuCheckboxItem
      key={option.value}
      checked={selectedValues.includes(option.value)}
      onCheckedChange={(checked: boolean) => {
        handleToggleItem(option.value);
      }}
      onSelect={(e) => e.preventDefault()}
      className={`flex items-center gap-2 px-0 ${selectedValues.includes(option.value) ? 'pl-8' : ''}`}
    >
      {!selectedValues.includes(option.value) && (
        <div className="w-4 h-4 border rounded flex items-center justify-center" />
      )}
      <BodySmall className="flex-grow text-left truncate max-w-[200px]">{option.label}</BodySmall>
    </DropdownMenuCheckboxItem>
  );

  return (
    <DropdownMenu modal={false} open={forceOpen || isOpen} onOpenChange={setIsOpen}>
      <DropdownMenuTrigger asChild>
        <Button variant="outline" className={'rounded-md flex justify-between w-full'} size="sm">
          <BodySmall className="truncate text-left">{getDisplayLabel()}</BodySmall>
          <div className="flex items-center gap-2">
            {selectedValues.length > 0 && (
              <button
                onClick={clearSelection}
                className="p-1.5 hover:bg-secondary/20 dark:hover:bg-gray-700/60 rounded-md transition-colors"
              >
                <X className="h-3 w-3" />
              </button>
            )}
            <ChevronDown
              className={`h-4 w-4 transition-transform duration-200 ${isOpen ? 'rotate-180' : ''}`}
            />
          </div>
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuPrimitive.Portal>
        <DropdownMenuContent
          className="w-56 rounded-md"
          onCloseAutoFocus={(e) => e.preventDefault()}
          onKeyDown={(e) => {
            e.stopPropagation();
          }}
        >
          {!isLoading && (
            <div className="border-b">
              <div className="flex items-center px-2 py-0">
                <Search className="h-4 w-4 mr-2 text-secondary" />
                <Input
                  placeholder="Search..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  onClick={(e) => e.stopPropagation()}
                  onKeyDown={(e) => {
                    e.stopPropagation();
                  }}
                  className="h-8 border-0 focus-visible:ring-0 focus-visible:ring-offset-0 p-0"
                />
              </div>
            </div>
          )}
          {isLoading ? (
            <DropdownSkeleton />
          ) : (
            <div className="max-h-[300px] overflow-y-auto">
              <div className="px-2">
                <DropdownMenuCheckboxItem
                  checked={selectAll}
                  onCheckedChange={(checked: boolean) => {
                    setSelectAll((prev) => !prev);
                    onChange(checked ? options.map((option) => option.value) : []);
                  }}
                  onSelect={(e) => e.preventDefault()}
                  className={`flex items-center gap-2 px-0 ${selectAll ? 'pl-8' : ''}`}
                >
                  {!selectAll && (
                    <div className="w-4 h-4 border rounded flex items-center justify-center" />
                  )}
                  <BodySmall className="flex-grow text-left truncate max-w-[200px]">
                    Select All
                  </BodySmall>
                </DropdownMenuCheckboxItem>
              </div>
              <DropdownMenuSeparator />
              {selectedItems.length > 0 && (
                <>
                  <BodySmall className="px-2 py-1" isSecondary={true}>
                    Selected
                  </BodySmall>
                  {selectedItems.map(renderOption)}
                  <DropdownMenuSeparator />
                </>
              )}
              <BodySmall className="px-2 py-1" isSecondary={true}>
                {label}
              </BodySmall>
              <DropdownMenuSeparator />
              <div className="px-2">{unselectedFilteredOptions.map(renderOption)}</div>
            </div>
          )}
        </DropdownMenuContent>
      </DropdownMenuPrimitive.Portal>
    </DropdownMenu>
  );
};
