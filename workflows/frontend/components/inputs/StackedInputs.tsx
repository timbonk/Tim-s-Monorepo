import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { BodySmall } from '@/components/typography/brand';
import { cn } from '@/lib/utils';
import { X, PlusIcon } from 'lucide-react';
import { useEffect, useMemo, useRef } from 'react';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';

export interface StackedInputItem {
  id?: string;
  primaryValue: string;
  secondaryValue?: string;
  tertiaryValue?: string;
  quaternaryValue?: string;
  [key: string]: any; // For any additional properties
}

export interface SelectOption {
  value: string;
  label: string;
  icon?: React.ReactNode;
}

type InputType = 'text' | 'select' | 'button' | 'none';
type ButtonVariant = 'default' | 'destructive' | 'outline' | 'secondary' | 'ghost' | 'link';

export interface AdditionalInput {
  key: string;
  label: string;
  type: 'text' | 'select' | 'slider';
  placeholder?: string;
  options?: SelectOption[];
  min?: number;
  max?: number;
  step?: number;
  width?: string;
  renderCustomInput?: (
    item: StackedInputItem,
    index: number,
    onChange: (value: any) => void,
  ) => React.ReactNode;
}

interface StackedInputsProps {
  items: StackedInputItem[];
  onItemChange: (index: number, field: string, value: string | number) => void;
  onItemRemove: (index: number) => void;
  onItemAdd?: (() => void) | null;
  onItemClick?: (index: number, field: string) => void;
  primaryLabel?: string;
  secondaryLabel?: string;
  primaryPlaceholder?: string;
  secondaryPlaceholder?: string;
  tertiaryLabel?: string;
  tertiaryPlaceholder?: string;
  quaternaryLabel?: string;
  quaternaryPlaceholder?: string;
  primaryWidth?: string;
  secondaryWidth?: string;
  tertiaryWidth?: string;
  quaternaryWidth?: string;
  primaryInputType?: InputType;
  secondaryInputType?: InputType;
  tertiaryInputType?: InputType;
  quaternaryInputType?: InputType;
  primarySelectOptions?:
    | SelectOption[]
    | ((rowIdx: number, item: StackedInputItem) => SelectOption[]);
  secondarySelectOptions?: SelectOption[] | SelectOption[][];
  tertiarySelectOptions?: SelectOption[];
  quaternarySelectOptions?: SelectOption[];
  primaryInputTypeVariant?: string;
  secondaryInputTypeVariant?: string;
  tertiaryInputTypeVariant?: string;
  quaternaryInputTypeVariant?: string;
  isRemoveActiveSelectOptions?: boolean;
  disableAddButton?: boolean;
  disableFirstRemoveButton?: boolean;
  primaryFieldName?: string;
  secondaryFieldName?: string;
  tertiaryFieldName?: string;
  quaternaryFieldName?: string;
  additionalInputs?: AdditionalInput[];
  renderAdditionalInputs?: ((item: StackedInputItem, index: number) => React.ReactNode) | null;
  disabled?: boolean;
  forceEnableRemoveButton?: boolean;
  hideAddButton?: boolean;
  hideRemoveButton?: boolean;
  disablePrimaryInput?: boolean;
  disableSecondaryInput?: boolean;
  disableTertiaryInput?: boolean;
  disableQuaternaryInput?: boolean;
  rowPadding?: string;
}

export const StackedInputs = ({
  items,
  onItemChange,
  onItemRemove,
  onItemAdd,
  onItemClick,
  primaryLabel = 'Primary',
  secondaryLabel = 'Secondary',
  primaryPlaceholder = 'Enter primary value...',
  secondaryPlaceholder = 'Enter secondary value...',
  tertiaryLabel = 'Tertiary',
  tertiaryPlaceholder = 'Enter tertiary value...',
  quaternaryLabel = 'Quaternary',
  quaternaryPlaceholder = 'Enter quaternary value...',
  primaryWidth = 'flex-1',
  secondaryWidth = 'w-[20%]',
  tertiaryWidth = 'w-[30%]',
  quaternaryWidth = 'w-[10%]',
  primaryInputType = 'text',
  secondaryInputType = 'text',
  tertiaryInputType = 'none',
  quaternaryInputType = 'none',
  primaryInputTypeVariant = 'default',
  secondaryInputTypeVariant = 'default',
  tertiaryInputTypeVariant = 'default',
  quaternaryInputTypeVariant = 'default',
  primarySelectOptions = [],
  secondarySelectOptions = [],
  tertiarySelectOptions = [],
  quaternarySelectOptions = [],
  isRemoveActiveSelectOptions = false,
  disableAddButton = false,
  disableFirstRemoveButton = false,
  primaryFieldName = 'primaryValue',
  secondaryFieldName = 'secondaryValue',
  tertiaryFieldName = 'tertiaryValue',
  quaternaryFieldName = 'quaternaryValue',
  additionalInputs = [],
  renderAdditionalInputs,
  disabled,
  forceEnableRemoveButton,
  hideAddButton,
  hideRemoveButton,
  disablePrimaryInput = false,
  disableSecondaryInput = false,
  disableTertiaryInput = false,
  disableQuaternaryInput = false,
  rowPadding,
}: StackedInputsProps) => {
  const inputRefs = useRef<(HTMLInputElement | null)[]>([]);

  // Normalize secondarySelectOptions to always be SelectOption[][]
  const normalizedSecondarySelectOptions: SelectOption[][] = useMemo(() => {
    if (Array.isArray(secondarySelectOptions) && Array.isArray(secondarySelectOptions[0])) {
      // It was already a SelectOption[][]
      return secondarySelectOptions as SelectOption[][];
    } else if (secondarySelectOptions && Array.isArray(secondarySelectOptions)) {
      // Single SelectOption[] - duplicate for all rows
      const options = secondarySelectOptions as SelectOption[];
      return Array(items.length).fill(options);
    } else {
      // Base case should never be hit
      return [];
    }
  }, [secondarySelectOptions, items.length]);

  useEffect(() => {
    const lastIndex = items.length - 1;
    if (lastIndex >= 0 && inputRefs.current[lastIndex]) {
      inputRefs.current[lastIndex]?.focus();
    }
  }, [items.length]);

  const renderSecondaryInput = (item: StackedInputItem, index: number) => {
    if (secondaryInputType === 'none') return null;

    if (secondaryInputType === 'select') {
      const currentItemSpecificOptions: SelectOption[] =
        normalizedSecondarySelectOptions[index] || [];

      const filteredOptions = isRemoveActiveSelectOptions
        ? currentItemSpecificOptions.filter(
            (option) =>
              option.value === item[secondaryFieldName] ||
              !items.some(
                (otherItem, otherIndex) =>
                  otherIndex !== index && otherItem[secondaryFieldName] === option.value,
              ),
          )
        : currentItemSpecificOptions;

      return (
        <div className={`${secondaryWidth} min-w-0 min-w-[120px]`}>
          {index === 0 && (
            <BodySmall className={cn(disabled && 'text-secondary')}>{secondaryLabel}</BodySmall>
          )}
          <Select
            value={item[secondaryFieldName] || ''}
            onValueChange={(value) => onItemChange(index, secondaryFieldName, value)}
            disabled={
              disabled ||
              disableSecondaryInput ||
              filteredOptions.length === 0 ||
              (filteredOptions.length === 1 &&
                item[secondaryFieldName] === filteredOptions[0].value)
            }
          >
            <SelectTrigger className="w-full bg-background dark:bg-neutral-800/50 border-border flex-grow mt-1 rounded-full min-w-0">
              <SelectValue
                placeholder={
                  filteredOptions.length === 0 ? 'No options available' : secondaryPlaceholder
                }
                className="truncate max-w-full"
              />
            </SelectTrigger>
            <SelectContent>
              {filteredOptions.map((option) => (
                <SelectItem key={option.value} value={option.value}>
                  <span className="flex items-center gap-2">
                    {option.icon}
                    <span className="truncate" title={option.label}>
                      {option.label}
                    </span>
                  </span>
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      );
    }

    if (secondaryInputType === 'button' && onItemClick) {
      return (
        <div className={secondaryWidth}>
          {index === 0 && <div className="h-6" />}
          <Button
            className="rounded-full w-full h-9"
            onClick={(e) => onItemClick(index, secondaryFieldName)}
            variant={secondaryInputTypeVariant as ButtonVariant}
            disabled={disabled || disableSecondaryInput}
          >
            <span className="truncate">{item.secondaryValue}</span>
          </Button>
        </div>
      );
    }

    return (
      <div className={secondaryWidth}>
        {index === 0 && (
          <BodySmall className={cn(disabled && 'text-secondary')}>{secondaryLabel}</BodySmall>
        )}
        <Input
          ref={(el) => {
            inputRefs.current[index] = el;
          }}
          className="rounded-full mt-1"
          placeholder={secondaryPlaceholder}
          value={item[secondaryFieldName] || ''}
          onChange={(e) => onItemChange(index, secondaryFieldName, e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && index === items.length - 1 && onItemAdd) {
              e.preventDefault();
              onItemAdd();
            }
          }}
          disabled={disabled || disableSecondaryInput}
        />
      </div>
    );
  };

  const renderTertiaryInput = (item: StackedInputItem, index: number) => {
    if (tertiaryInputType === 'none') return null;

    if (tertiaryInputType === 'select') {
      const filteredOptions = isRemoveActiveSelectOptions
        ? tertiarySelectOptions.filter(
            (option) =>
              option.value === item[tertiaryFieldName] ||
              !items.some(
                (otherItem, otherIndex) =>
                  otherIndex !== index && otherItem[tertiaryFieldName] === option.value,
              ),
          )
        : tertiarySelectOptions;

      return (
        <div className={`${tertiaryWidth} min-w-0 min-w-[120px]`}>
          {index === 0 && (
            <BodySmall className={cn(disabled && 'text-secondary')}>{tertiaryLabel}</BodySmall>
          )}
          <Select
            value={item[tertiaryFieldName] || ''}
            onValueChange={(value) => onItemChange(index, tertiaryFieldName, value)}
            disabled={disabled || disableTertiaryInput}
          >
            <SelectTrigger className="w-full bg-background dark:bg-neutral-800/50 border-border flex-grow mt-1 rounded-full min-w-0">
              <SelectValue placeholder={tertiaryPlaceholder} className="truncate max-w-full" />
            </SelectTrigger>
            <SelectContent>
              {filteredOptions.map((option) => (
                <SelectItem key={option.value} value={option.value}>
                  <span className="flex items-center gap-2">
                    {option.icon}
                    <span className="truncate" title={option.label}>
                      {option.label}
                    </span>
                  </span>
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      );
    }

    if (tertiaryInputType === 'button' && onItemClick) {
      return (
        <div className={tertiaryWidth}>
          {index === 0 && <div className="h-6" />}
          <Button
            className="rounded-full mt-1 w-full h-8"
            onClick={(e) => onItemClick(index, tertiaryFieldName)}
            variant={tertiaryInputTypeVariant as ButtonVariant}
            disabled={disabled || disableTertiaryInput}
          >
            <span className="truncate">{item.tertiaryValue}</span>
          </Button>
        </div>
      );
    }

    return (
      <div className={tertiaryWidth}>
        {index === 0 && (
          <BodySmall className={cn(disabled && 'text-secondary')}>{tertiaryLabel}</BodySmall>
        )}
        <Input
          ref={(el) => {
            inputRefs.current[index] = el;
          }}
          className="rounded-full mt-1"
          placeholder={tertiaryPlaceholder}
          value={item[tertiaryFieldName] || ''}
          onChange={(e) => onItemChange(index, tertiaryFieldName, e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && index === items.length - 1 && onItemAdd) {
              e.preventDefault();
              onItemAdd();
            }
          }}
          disabled={disabled || disableTertiaryInput}
        />
      </div>
    );
  };

  const renderQuaternaryInput = (item: StackedInputItem, index: number) => {
    if (quaternaryInputType === 'none') return null;

    if (quaternaryInputType === 'select') {
      const filteredOptions = isRemoveActiveSelectOptions
        ? quaternarySelectOptions.filter(
            (option) =>
              option.value === item[quaternaryFieldName] ||
              !items.some(
                (otherItem, otherIndex) =>
                  otherIndex !== index && otherItem[quaternaryFieldName] === option.value,
              ),
          )
        : quaternarySelectOptions;

      return (
        <div className={`${quaternaryWidth} min-w-0 min-w-[120px]`}>
          {index === 0 && (
            <BodySmall className={cn(disabled && 'text-secondary')}>{quaternaryLabel}</BodySmall>
          )}
          <Select
            value={item[quaternaryFieldName] || ''}
            onValueChange={(value) => onItemChange(index, quaternaryFieldName, value)}
            disabled={disabled || disableQuaternaryInput}
          >
            <SelectTrigger className="w-full bg-background dark:bg-neutral-800/50 border-border flex-grow mt-1 rounded-full min-w-0">
              <SelectValue placeholder={quaternaryPlaceholder} className="truncate max-w-full" />
            </SelectTrigger>
            <SelectContent>
              {filteredOptions.map((option) => (
                <SelectItem key={option.value} value={option.value}>
                  <span className="flex items-center gap-2">
                    {option.icon}
                    <span className="truncate" title={option.label}>
                      {option.label}
                    </span>
                  </span>
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      );
    }

    if (quaternaryInputType === 'button' && onItemClick) {
      return (
        <div className={quaternaryWidth}>
          {index === 0 && <div className="h-6" />}
          <Button
            className="rounded-full mt-1 w-full h-8"
            onClick={(e) => onItemClick(index, quaternaryFieldName)}
            variant={quaternaryInputTypeVariant as ButtonVariant}
            disabled={disabled || disableQuaternaryInput}
          >
            <span className="truncate">{item.quaternaryValue}</span>
          </Button>
        </div>
      );
    }

    return (
      <div className={quaternaryWidth}>
        {index === 0 && (
          <BodySmall className={cn(disabled && 'text-secondary')}>{quaternaryLabel}</BodySmall>
        )}
        <Input
          ref={(el) => {
            inputRefs.current[index] = el;
          }}
          className="rounded-full mt-1"
          placeholder={quaternaryPlaceholder}
          value={item[quaternaryFieldName] || ''}
          onChange={(e) => onItemChange(index, quaternaryFieldName, e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && index === items.length - 1 && onItemAdd) {
              e.preventDefault();
              onItemAdd();
            }
          }}
          disabled={disabled || disableQuaternaryInput}
        />
      </div>
    );
  };

  return (
    <div className="space-y-2">
      {items.map((item, index) => (
        <div key={index} className={`space-y-4 ${rowPadding || ''}`}>
          <div className="flex items-start gap-2">
            <div className={`${primaryWidth} min-w-0 min-w-[120px]`}>
              {index === 0 && (
                <BodySmall className={cn(disabled && 'text-secondary')}>{primaryLabel}</BodySmall>
              )}
              {primaryInputType === 'select' ? (
                <Select
                  value={item[primaryFieldName] || ''}
                  onValueChange={(value) => onItemChange(index, primaryFieldName, value)}
                  disabled={disabled || disablePrimaryInput}
                >
                  <SelectTrigger className="w-full bg-background dark:bg-neutral-800/50 border-border flex-grow mt-1 rounded-full min-w-0">
                    <SelectValue placeholder={primaryPlaceholder} className="truncate max-w-full" />
                  </SelectTrigger>
                  <SelectContent>
                    {(typeof primarySelectOptions === 'function'
                      ? primarySelectOptions(index, item)
                      : primarySelectOptions || []
                    )
                      .filter((option) =>
                        isRemoveActiveSelectOptions
                          ? option.value === item[primaryFieldName] ||
                            !items.some(
                              (otherItem, otherIndex) =>
                                otherIndex !== index &&
                                otherItem[primaryFieldName] === option.value,
                            )
                          : true,
                      )
                      .map((option) => (
                        <SelectItem key={option.value} value={option.value}>
                          <span className="flex items-center gap-2">
                            {option.icon}
                            <span className="truncate" title={option.label}>
                              {option.label}
                            </span>
                          </span>
                        </SelectItem>
                      ))}
                  </SelectContent>
                </Select>
              ) : primaryInputType === 'button' && onItemClick ? (
                <Button
                  className="rounded-full w-full h-9"
                  onClick={(e) => onItemClick(index, primaryFieldName)}
                  variant={primaryInputTypeVariant as ButtonVariant}
                  disabled={disabled || disablePrimaryInput}
                >
                  <span className="truncate">{item[primaryFieldName]}</span>
                </Button>
              ) : (
                <Input
                  className="rounded-full mt-1"
                  placeholder={primaryPlaceholder}
                  value={item[primaryFieldName]}
                  onChange={(e) => onItemChange(index, primaryFieldName, e.target.value)}
                  disabled={disabled || disablePrimaryInput}
                />
              )}
            </div>

            {renderSecondaryInput(item, index)}

            {renderTertiaryInput(item, index)}

            {renderQuaternaryInput(item, index)}

            <div className="justify-center w-[50px]">
              {!hideRemoveButton && (
                <Button
                  variant="ghost"
                  size="icon"
                  onClick={() => onItemRemove(index)}
                  type="button"
                  className={cn(
                    'ml-2 w-4 h-4 hover:text-primary transition-colors',
                    index === 0 ? 'mt-9' : 'mt-4',
                  )}
                  disabled={
                    ((disableFirstRemoveButton && index === 0) || disabled) &&
                    !forceEnableRemoveButton
                  }
                >
                  <X className="h-4 w-4" />
                </Button>
              )}
              {items.length - 1 === index && !hideAddButton && onItemAdd && (
                <Button
                  variant="ghost"
                  size="icon"
                  onClick={onItemAdd}
                  className={cn(
                    'ml-2 w-4 h-4 hover:text-primary transition-colors',
                    index === 0 ? 'mt-8' : 'mt-4',
                  )}
                  disabled={disableAddButton || disabled}
                >
                  <PlusIcon className="h-4 w-4" />
                </Button>
              )}
            </div>
          </div>

          {/* Render additional inputs */}
          {renderAdditionalInputs
            ? renderAdditionalInputs(item, index)
            : additionalInputs.length > 0 && (
                <div className="mt-2 space-y-4">
                  {additionalInputs.map((input) => (
                    <div key={input.key} className={input.width || 'w-full'}>
                      {input.renderCustomInput ? (
                        input.renderCustomInput(item, index, (value) =>
                          onItemChange(index, input.key, value),
                        )
                      ) : (
                        <div className="space-y-1">
                          <BodySmall className={cn(disabled && 'text-secondary')}>
                            {input.label}
                          </BodySmall>
                          {input.type === 'select' ? (
                            <Select
                              value={item[input.key] || ''}
                              onValueChange={(value) => onItemChange(index, input.key, value)}
                              disabled={disabled || disablePrimaryInput}
                            >
                              <SelectTrigger className="w-full bg-background dark:bg-neutral-800/50 border-border flex-grow text-xs mt-1 rounded-full">
                                <SelectValue placeholder={input.placeholder} />
                              </SelectTrigger>
                              <SelectContent>
                                {(isRemoveActiveSelectOptions
                                  ? (input.options || []).filter(
                                      (option) =>
                                        option.value === item[input.key] ||
                                        !items.some(
                                          (otherItem, otherIndex) =>
                                            otherIndex !== index &&
                                            otherItem[input.key] === option.value,
                                        ),
                                    )
                                  : input.options
                                )?.map((option) => (
                                  <SelectItem key={option.value} value={option.value}>
                                    <span className="flex items-center gap-2">
                                      {option.icon}
                                      {option.label}
                                    </span>
                                  </SelectItem>
                                ))}
                              </SelectContent>
                            </Select>
                          ) : (
                            <Input
                              className="rounded-full mt-1"
                              placeholder={input.placeholder}
                              value={item[input.key] || ''}
                              onChange={(e) => onItemChange(index, input.key, e.target.value)}
                              disabled={disabled || disablePrimaryInput}
                            />
                          )}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
        </div>
      ))}
    </div>
  );
};
