import React, { useState } from 'react';
import { Button, ButtonProps } from '@/components/ui/button';
import {
  DropdownMenu,
  DropdownMenuTrigger,
  DropdownMenuContent,
  DropdownMenuSeparator,
  DropdownMenuCheckboxItem,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
} from '@/components/ui/dropdown-menu';
import { ChevronDown, X, Search } from 'lucide-react';
import { Input } from '@/components/ui/input';
import * as DropdownMenuPrimitive from '@radix-ui/react-dropdown-menu';
import { DropdownSkeleton } from '@/components/ui/dropdown-skeleton';
import { cn } from '@/lib/utils';
import { BodySmall } from '../typography/brand';
import { formatPhoneNumber } from '@/lib/formatters/formatPhoneNumber';

interface DropdownOption {
  label: string;
  value: string;
}

interface FilterDropdownProps {
  label: string; // The label for the dropdown.
  options: string[] | DropdownOption[]; // The list of options to display
  selectedOptions: string[]; // The currently selected options.
  onOptionToggle: (option: string) => void; // Callback to handle option selection.
  allowMultiple: boolean; // Boolean to determine if multiple selections are allowed.
  selectAllOption?: boolean; // Boolean to include a "Select All" option.
  onSelectAllToggle?: (checked: boolean) => void; // Callback to handle "Select All" selection.
  openDropdown: string | null; // The currently open dropdown, if any.
  handleDropdownOpen: (dropdownName: string) => void; // Callback to handle opening a dropdown.
  handleDropdownClose: () => void; // Callback to handle closing a dropdown.
  loading: boolean; // New prop to indicate loading state
  triggerClassName?: string; // Custom className for the trigger button
  labelClassName?: string; // Custom className for the label of the button
  showSelectedValue?: boolean; // New prop to control label display
  showSearch?: boolean; // Add this prop
  maximumSelections?: number; // Hides select all
  displayValueFn?: (value: string) => string;
  onlyOption?: boolean;
  variant?: ButtonProps['variant'];
  disableTruncation?: boolean; // New prop to control truncation
  expandContentWidth?: boolean; // New prop to allow content to expand beyond trigger width
  isOptionDisabled?: (value: string) => boolean; // Function to determine if an option should be disabled
  maxSelectionsMessage?: string; // Custom message to show when max selections reached
}

const FilterDropdown: React.FC<FilterDropdownProps> = ({
  label,
  options = [],
  selectedOptions = [],
  onOptionToggle,
  allowMultiple,
  selectAllOption = false,
  onSelectAllToggle,
  openDropdown,
  handleDropdownOpen,
  handleDropdownClose,
  loading,
  triggerClassName,
  labelClassName,
  showSearch = true, // Default to true
  maximumSelections = 0,
  displayValueFn,
  onlyOption,
  variant,
  disableTruncation = false, // Default to false
  expandContentWidth = false, // Default to false
  isOptionDisabled,
  maxSelectionsMessage,
}) => {
  const [searchQuery, setSearchQuery] = useState('');

  // Reset search query only when dropdown closes
  React.useEffect(() => {
    if (openDropdown !== label && searchQuery !== '') {
      setSearchQuery('');
    }
  }, [openDropdown, label, searchQuery]);

  // Filter selected options to only include those that are still in the available options
  const { validSelectedOptions, invalidSelectedOptions } = React.useMemo(() => {
    const valid = selectedOptions.filter((option) =>
      options.some((opt) => (typeof opt === 'string' ? opt === option : opt.value === option)),
    );
    const invalid = selectedOptions.filter(
      (option) =>
        !options.some((opt) => (typeof opt === 'string' ? opt === option : opt.value === option)),
    );
    return { validSelectedOptions: valid, invalidSelectedOptions: invalid };
  }, [selectedOptions, options]);

  // Process invalid options only when options change
  React.useEffect(() => {
    if (invalidSelectedOptions.length > 0) {
      // Batch all invalid option removals into a single update
      const batchRemoveInvalidOptions = () => {
        // Create a Set of invalid options for O(1) lookup
        const invalidSet = new Set(invalidSelectedOptions);

        // Filter out invalid options from selectedOptions
        const newSelectedOptions = selectedOptions.filter((opt) => !invalidSet.has(opt));

        // If there are changes, update the parent component
        if (newSelectedOptions.length !== selectedOptions.length) {
          // Call onOptionToggle for each invalid option
          invalidSelectedOptions.forEach((option) => {
            onOptionToggle(option);
          });
        }
      };

      batchRemoveInvalidOptions();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [options]); // Only run when options change, not selectedOptions

  const filteredOptions = React.useMemo(() => {
    // Convert options to a consistent format for filtering
    return options
      .map((option) => {
        if (typeof option === 'string') {
          return { label: option, value: option };
        }
        return option as DropdownOption;
      })
      .filter((option) => {
        // Search in both label and value, case insensitive
        return (
          option.label.toLowerCase().includes(searchQuery.toLowerCase()) ||
          option.value.toLowerCase().includes(searchQuery.toLowerCase())
        );
      })
      .map((option) => option.value); // Convert back to just values for compatibility
  }, [options, searchQuery]);

  const selectedItems = filteredOptions.filter((opt) => validSelectedOptions.includes(opt));
  const unselectedFilteredOptions = filteredOptions.filter(
    (opt) => !validSelectedOptions.includes(opt),
  );

  const clearSelection = (e: React.MouseEvent) => {
    e.stopPropagation();
    e.preventDefault();
    validSelectedOptions.forEach((option) => {
      onOptionToggle(option);
    });
    handleDropdownClose(); // Explicitly close the dropdown
  };

  const getOptionLabel = (option: string) => {
    const foundOption =
      typeof options[0] === 'string'
        ? option
        : (options as DropdownOption[]).find((o) => o.value === option)?.label || option;

    // Check if the option is a phone number (starts with + followed by digits)
    if (typeof foundOption === 'string' && /^\+\d+$/.test(foundOption)) {
      return formatPhoneNumber(foundOption);
    }

    return displayValueFn
      ? displayValueFn(option)
      : foundOption.charAt(0).toUpperCase() + foundOption.slice(1);
  };

  const handleOpenChange = (open: boolean) => {
    if (open) {
      handleDropdownOpen(label);
    } else {
      handleDropdownClose();
    }
  };

  const getButtonLabel = () => {
    if (validSelectedOptions.length === 0) {
      return label;
    }

    // Find the option object for the selected value
    if (validSelectedOptions.length === 1) {
      // Handle case where options might be objects with label/value
      const selectedOption = validSelectedOptions[0];
      let displayText = selectedOption;

      // Try to find the label for this value if options are objects
      if (typeof options[0] !== 'string') {
        const foundOption = (options as DropdownOption[]).find(
          (opt) => opt.value === selectedOption,
        );
        if (foundOption) {
          displayText = foundOption.label;
        }
      }

      // Format the text
      const text = displayValueFn
        ? displayValueFn(selectedOption)
        : typeof displayText === 'string'
          ? displayText.charAt(0).toUpperCase() + displayText.slice(1)
          : String(displayText);

      // Check if the option is a phone number (starts with + followed by digits)
      if (/^\+\d+$/.test(text)) {
        return formatPhoneNumber(text);
      }

      return disableTruncation ? text : text.length > 20 ? text.slice(0, 20) + '...' : text;
    }

    // Multiple selections
    const firstSelectedOption = validSelectedOptions[0];
    let firstDisplayText = firstSelectedOption;

    // Try to find the label for this value if options are objects
    if (typeof options[0] !== 'string') {
      const foundOption = (options as DropdownOption[]).find(
        (opt) => opt.value === firstSelectedOption,
      );
      if (foundOption) {
        firstDisplayText = foundOption.label;
      }
    }

    // Format the text
    const firstOption = displayValueFn
      ? displayValueFn(firstSelectedOption)
      : typeof firstDisplayText === 'string'
        ? firstDisplayText.charAt(0).toUpperCase() + firstDisplayText.slice(1)
        : String(firstDisplayText);

    return disableTruncation
      ? `${firstOption} +${validSelectedOptions.length - 1}`
      : `${firstOption.length > 15 ? firstOption.slice(0, 15) + '...' : firstOption} +${validSelectedOptions.length - 1}`;
  };

  const renderOptions = () => {
    if (allowMultiple) {
      return (
        <>
          {selectAllOption && onSelectAllToggle && searchQuery === '' && (
            <>
              {maximumSelections === 0 ? (
                <DropdownMenuCheckboxItem
                  checked={
                    validSelectedOptions.length === filteredOptions.length &&
                    filteredOptions.length > 0
                  }
                  onCheckedChange={(checked) => {
                    if (onSelectAllToggle) {
                      onSelectAllToggle(Boolean(checked));
                      return;
                    }
                    if (checked) {
                      const optionsToToggle = filteredOptions;
                      optionsToToggle.forEach((optValue) => {
                        if (!validSelectedOptions.includes(optValue)) {
                          onOptionToggle(optValue);
                        }
                      });
                    } else {
                      validSelectedOptions.forEach((option) => {
                        if (filteredOptions.includes(option)) {
                          onOptionToggle(option);
                        }
                      });
                    }
                  }}
                  onSelect={(e) => e.preventDefault()}
                  className={`flex items-center gap-2 first:rounded-t-lg ${validSelectedOptions.length === options.length ? 'pl-8' : 'pl-2'}`}
                >
                  {validSelectedOptions.length !== options.length && (
                    <div className="w-4 h-4 border rounded flex items-center justify-center" />
                  )}
                  <BodySmall className="flex-grow text-left">Select all</BodySmall>
                </DropdownMenuCheckboxItem>
              ) : (
                <DropdownMenuCheckboxItem className="flex items-center first:rounded-t-lg">
                  <span className="text-left text-placeholder">
                    Maximum {maximumSelections} items
                  </span>
                </DropdownMenuCheckboxItem>
              )}
              <DropdownMenuSeparator />
            </>
          )}

          {selectedItems.length > 0 && (
            <>
              <BodySmall className="px-2 pt-2 pb-1" isSecondary={true}>
                Selected
              </BodySmall>
              {selectedItems.map((option) => (
                <DropdownMenuCheckboxItem
                  key={option}
                  checked={true}
                  onCheckedChange={() => onOptionToggle(option)}
                  onSelect={(e) => e.preventDefault()}
                  className="flex items-center gap-2 pl-8"
                >
                  <BodySmall
                    className={`flex-grow text-left ${disableTruncation || expandContentWidth ? '' : 'truncate max-w-[200px]'}`}
                  >
                    {getOptionLabel(option)}
                  </BodySmall>
                </DropdownMenuCheckboxItem>
              ))}
              {validSelectedOptions.length !== filteredOptions.length && <DropdownMenuSeparator />}
            </>
          )}

          {/* Show max selections message if provided and conditions are met */}
          {maxSelectionsMessage &&
            unselectedFilteredOptions.some((opt) => isOptionDisabled?.(opt)) && (
              <>
                <div className="px-2 py-2 bg-muted/50">
                  <BodySmall className="text-secondary italic">{maxSelectionsMessage}</BodySmall>
                </div>
                <DropdownMenuSeparator />
              </>
            )}

          {/* Show label only when there are unselected filtered options or no search query */}
          {unselectedFilteredOptions.length > 0 && (
            <>
              <div className="flex items-center justify-between pt-2 pb-1 px-2">
                <BodySmall className="" isSecondary={true}>
                  {label}
                </BodySmall>
              </div>
              <DropdownMenuSeparator />
            </>
          )}

          {/* Display "No results found" when searching with no results */}
          {searchQuery !== '' &&
            unselectedFilteredOptions.length === 0 &&
            selectedItems.length === 0 && (
              <div className="px-2 py-2">
                <BodySmall className="text-secondary">No results found</BodySmall>
              </div>
            )}

          {unselectedFilteredOptions.map((option, index) => {
            const isDisabled = isOptionDisabled?.(option) ?? false;
            return (
              <DropdownMenuCheckboxItem
                key={option}
                checked={false}
                disabled={isDisabled}
                onCheckedChange={() => !isDisabled && onOptionToggle(option)}
                onSelect={(e) => e.preventDefault()}
                className={`flex items-center gap-2 pl-2 w-full group relative ${index === unselectedFilteredOptions.length - 1 ? 'last:rounded-b-lg' : ''}`}
              >
                <div className="min-w-4 min-h-4 border rounded flex items-center justify-center flex-shrink-0" />
                <BodySmall
                  className={`flex-grow text-left ${disableTruncation || expandContentWidth ? '' : 'truncate max-w-full inline-block'}`}
                >
                  {getOptionLabel(option)}
                </BodySmall>
              </DropdownMenuCheckboxItem>
            );
          })}
        </>
      );
    }

    return (
      <DropdownMenuRadioGroup value={selectedOptions[0] || ''} className="p-0 m-0">
        {/* Display "No results found" when searching with no results */}
        {searchQuery !== '' && filteredOptions.length === 0 && (
          <div className="px-2 py-2">
            <BodySmall className="text-secondary">No results found</BodySmall>
          </div>
        )}

        {filteredOptions?.map((option, index) => (
          <DropdownMenuRadioItem
            key={option}
            value={option}
            onClick={() => onOptionToggle(option)}
            className={`flex items-center gap-2 pl-8 overflow-hidden w-full`}
          >
            <span
              className={`flex-grow text-left ${disableTruncation || expandContentWidth ? '' : 'truncate max-w-full'}`}
            >
              {getOptionLabel(option)}
            </span>
          </DropdownMenuRadioItem>
        ))}
      </DropdownMenuRadioGroup>
    );
  };

  return (
    <DropdownMenu modal={false} open={openDropdown === label} onOpenChange={handleOpenChange}>
      <DropdownMenuTrigger asChild>
        <Button
          variant={variant ? variant : 'outline'}
          size="sm"
          className={cn(
            onlyOption ? 'gap-0' : 'gap-2',
            `flex items-center justify-between rounded-md ${triggerClassName || ''}`,
          )}
          disabled={onlyOption}
        >
          <BodySmall className={`truncate ${labelClassName}`}>{getButtonLabel()}</BodySmall>
          <div className="flex items-center gap-2">
            {allowMultiple && selectedOptions.length > 0 && (
              <span
                onClick={clearSelection}
                className="p-1.5 rounded-full transition-colors duration-150 cursor-pointer"
              >
                <X className="h-3 w-3" />
              </span>
            )}
            {!onlyOption && (
              <ChevronDown
                className={`h-4 w-4 transition-transform duration-200 ${openDropdown === label ? 'rotate-180' : ''}`}
              />
            )}
          </div>
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuPrimitive.Portal>
        <DropdownMenuContent
          className={`${expandContentWidth ? 'w-auto min-w-56 max-w-96' : 'w-56'} rounded-md`}
          onCloseAutoFocus={(e) => e.preventDefault()}
          onKeyDown={(e) => {
            e.stopPropagation();
          }}
          sideOffset={6}
          align="end"
          alignOffset={0}
        >
          {showSearch && !loading && (
            <div className="border-b">
              <div className="flex items-center px-2 py-0">
                <Search className="h-4 w-4 mr-2 text-secondary" />
                <Input
                  placeholder={`Search...`}
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  onClick={(e) => e.stopPropagation()}
                  onKeyDown={(e) => {
                    e.stopPropagation();
                  }}
                  className="h-8 border-0 focus-visible:ring-0 focus-visible:ring-offset-0 p-0 text-secondary"
                />
              </div>
            </div>
          )}
          {loading ? (
            <DropdownSkeleton />
          ) : (
            <div
              style={{
                maxHeight: '300px',
                overflowY: 'auto',
                overflowX: 'hidden', // Prevent horizontal scrolling
              }}
              className="p-0"
            >
              {renderOptions()}
            </div>
          )}
        </DropdownMenuContent>
      </DropdownMenuPrimitive.Portal>
    </DropdownMenu>
  );
};

export default FilterDropdown;
