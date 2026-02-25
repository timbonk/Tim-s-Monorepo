'use client';

import {
  PortalToFollowElem,
  PortalToFollowElemContent,
  PortalToFollowElemTrigger,
} from '@/app/components/portal-to-follow-elem';
import classNames from '@/utils/classnames';
import { Combobox, Listbox, Transition } from '@headlessui/react';
import { CheckIcon, ChevronDownIcon, ChevronUpIcon, XMarkIcon } from '@heroicons/react/20/solid';
import type { FC } from 'react';
import React, { Fragment, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';

const defaultItems = [
  { value: 1, name: 'option1' },
  { value: 2, name: 'option2' },
  { value: 3, name: 'option3' },
  { value: 4, name: 'option4' },
  { value: 5, name: 'option5' },
  { value: 6, name: 'option6' },
  { value: 7, name: 'option7' },
];

export type Item = {
  value: number | string;
  name: string;
};

export type ISelectProps = {
  className?: string;
  wrapperClassName?: string;
  items?: Item[];
  defaultValue?: number | string;
  disabled?: boolean;
  onSelect: (value: Item) => void;
  allowSearch?: boolean;
  bgClassName?: string;
  placeholder?: string;
  overlayClassName?: string;
  optionClassName?: string;
};
const Select: FC<ISelectProps> = ({
  className,
  items = defaultItems,
  defaultValue = 1,
  disabled = false,
  onSelect,
  allowSearch = true,
  bgClassName = 'bg-background dark:bg-[#1E2022] text-gray-700 dark:text-white',
  overlayClassName,
  optionClassName,
  placeholder,
}) => {
  const [query, setQuery] = useState('');
  const [open, setOpen] = useState(false);

  const [selectedItem, setSelectedItem] = useState<Item | null>(null);
  useEffect(() => {
    let defaultSelect = null;
    const existed = items.find((item: Item) => item.value === defaultValue);
    if (existed) defaultSelect = existed;

    setSelectedItem(defaultSelect);
  }, [defaultValue]);

  const filteredItems: Item[] =
    query === ''
      ? items
      : items.filter((item) => {
          return item.name.toLowerCase().includes(query.toLowerCase());
        });

  return (
    <Combobox
      as="div"
      disabled={disabled}
      value={selectedItem}
      className={className}
      onChange={(value: Item | null) => {
        if (!disabled) {
          if (value !== null) {
            setSelectedItem(value);
            setOpen(false);
            onSelect(value);
          } else {
            // Handle clearing/resetting the selection
            setSelectedItem(null);
            setOpen(false);
          }
        }
      }}
    >
      <div className={classNames('relative')}>
        <div className="group text-gray-800">
          <Combobox.Button
            onClick={() => {
              if (!disabled) setOpen(!open);
            }}
            className={classNames(
              optionClassName,
              `flex items-center h-9 w-full rounded-lg border-0 ${bgClassName} py-1.5 pl-3 pr-10 shadow-sm sm:text-sm sm:leading-6 focus-visible:outline-none focus-visible:bg-background group-hover:bg-background`,
            )}
          >
            <div className="w-0 grow text-left truncate" title={selectedItem?.name}>
              {selectedItem?.name || placeholder}
            </div>
          </Combobox.Button>
          <Combobox.Button
            className="absolute inset-y-0 right-0 flex items-center rounded-r-md px-2 focus:outline-none group-hover:bg-background"
            onClick={() => {
              if (!disabled) setOpen(!open);
            }}
          >
            {open ? <ChevronUpIcon className="h-5 w-5" /> : <ChevronDownIcon className="h-5 w-5" />}
          </Combobox.Button>
        </div>

        {filteredItems.length > 0 && (
          <Combobox.Options
            className={`absolute z-10 mt-1 px-1 max-h-36 w-full overflow-auto rounded-md bg-white py-1 text-base shadow-lg border-border border-[0.5px] focus:outline-none sm:text-sm ${overlayClassName}`}
          >
            {filteredItems.map((item: Item) => (
              <Combobox.Option
                key={item.value}
                value={item}
                className={({ active }: { active: boolean }) =>
                  classNames(
                    optionClassName,
                    'relative cursor-default select-none py-2 pl-3 pr-9 rounded-lg hover:bg-background text-gray-700',
                    active ? 'bg-background' : '',
                  )
                }
              >
                {({ /* active, */ selected }) => (
                  <>
                    <span className={classNames('block', selected && 'font-normal')}>
                      {item.name}
                    </span>
                    {selected && (
                      <span
                        className={classNames(
                          'absolute inset-y-0 right-0 flex items-center pr-4 text-gray-700',
                        )}
                      >
                        <CheckIcon className="h-5 w-5" aria-hidden="true" />
                      </span>
                    )}
                  </>
                )}
              </Combobox.Option>
            ))}
          </Combobox.Options>
        )}
      </div>
    </Combobox>
  );
};

const SimpleSelect: FC<ISelectProps> = ({
  className,
  wrapperClassName = '',
  items = defaultItems,
  defaultValue = defaultItems[0].value,
  disabled = false,
  onSelect,
  placeholder,
}) => {
  const { t } = useTranslation();
  const localPlaceholder = placeholder || t('common.placeholder.select');

  const [selectedItem, setSelectedItem] = useState<Item | null>(null);
  useEffect(() => {
    let defaultSelect = null;
    const existed = items.find((item: Item) => item.value === defaultValue);
    if (existed) defaultSelect = existed;

    setSelectedItem(defaultSelect);
  }, [defaultValue]);
  return (
    <Listbox
      value={selectedItem}
      onChange={(value: Item | null) => {
        if (!disabled) {
          if (value !== null) {
            setSelectedItem(value);
            onSelect(value);
          } else {
            // Handle clearing/resetting the selection
            setSelectedItem(null);
          }
        }
      }}
    >
      <div className={`relative h-9 ${wrapperClassName}`}>
        <Listbox.Button
          className={`w-full h-full rounded-lg border-0 py-1.5 pl-3 pr-10 sm:text-sm sm:leading-6 focus-visible:outline-none focus-visible:bg-background dark:focus-visible:bg-background group-hover:bg-background dark:group-hover:bg-background ${
            disabled ? 'cursor-not-allowed' : 'cursor-pointer'
          } ${className}`}
        >
          <span
            className={classNames(
              'block truncate text-left',
              !selectedItem?.name && 'text-gray-400',
            )}
          >
            {selectedItem?.name ?? localPlaceholder}
          </span>
          <span className="absolute inset-y-0 right-0 flex items-center pr-2">
            {selectedItem ? (
              <XMarkIcon
                onClick={(e) => {
                  e.stopPropagation();
                  setSelectedItem(null);
                  // Note: We don't call onSelect here as clearing represents "no selection"
                  // rather than selecting an empty item. Consumers should handle this via
                  // their own state management if needed.
                }}
                className="h-5 w-5 text-gray-400 cursor-pointer"
                aria-hidden="false"
              />
            ) : (
              <ChevronDownIcon className="h-5 w-5 text-gray-400" aria-hidden="true" />
            )}
          </span>
        </Listbox.Button>
        {!disabled && (
          <Transition
            as={Fragment}
            leave="transition ease-in duration-100"
            leaveFrom="opacity-100"
            leaveTo="opacity-0"
          >
            <Listbox.Options className="absolute z-10 mt-1 px-1 max-h-60 w-full overflow-auto rounded-md bg-white py-1 text-base shadow-lg border-border border-[0.5px] focus:outline-none sm:text-sm">
              {items.map((item: Item) => (
                <Listbox.Option
                  key={item.value}
                  className={({ active }) =>
                    `relative cursor-pointer select-none py-2 pl-3 pr-9 rounded-lg hover:bg-[#1E2022] text-gray-700 ${
                      active ? 'bg-[#1E2022]' : ''
                    }`
                  }
                  value={item}
                  disabled={disabled}
                >
                  {({ /* active, */ selected }) => (
                    <>
                      <span className={classNames('block', selected && 'font-normal')}>
                        {item.name}
                      </span>
                      {selected && (
                        <span
                          className={classNames(
                            'absolute inset-y-0 right-0 flex items-center pr-4 text-gray-700',
                          )}
                        >
                          <CheckIcon className="h-5 w-5" aria-hidden="true" />
                        </span>
                      )}
                    </>
                  )}
                </Listbox.Option>
              ))}
            </Listbox.Options>
          </Transition>
        )}
      </div>
    </Listbox>
  );
};

type PortalSelectProps = {
  value: string | number;
  onSelect: (value: Item) => void;
  items: Item[];
  placeholder?: string;
  popupClassName?: string;
};
const PortalSelect: FC<PortalSelectProps> = ({
  value,
  onSelect,
  items,
  placeholder,
  popupClassName,
}) => {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const localPlaceholder = placeholder || t('common.placeholder.select');
  const selectedItem = items.find((item) => item.value === value);

  return (
    <PortalToFollowElem open={open} onOpenChange={setOpen} placement="bottom-start" offset={4}>
      <PortalToFollowElemTrigger onClick={() => setOpen((v) => !v)} className="w-full">
        <div
          className={`
            flex items-center justify-between px-2.5 h-9 rounded-lg border-0 bg-background dark:bg-[#1E2022] text-gray-700 dark:text-white text-sm cursor-pointer 
          `}
          title={selectedItem?.name}
        >
          <span
            className={`
              grow truncate
              ${!selectedItem?.name && 'text-gray-400'}
            `}
          >
            {selectedItem?.name ?? localPlaceholder}
          </span>
          <ChevronDownIcon className="shrink-0 h-4 w-4 text-gray-400" />
        </div>
      </PortalToFollowElemTrigger>
      <PortalToFollowElemContent className={`z-20 ${popupClassName}`}>
        <div className="px-1 py-1 max-h-60 overflow-auto rounded-md bg-white text-base shadow-lg border-border border-[0.5px] focus:outline-none sm:text-sm">
          {items.map((item: Item) => (
            <div
              key={item.value}
              className={`
                flex items-center justify-between px-2.5 h-9 cursor-pointer rounded-lg hover:bg-[#1E2022] text-gray-700
                ${item.value === value && 'bg-[#1E2022]'}
              `}
              title={item.name}
              onClick={() => {
                onSelect(item);
                setOpen(false);
              }}
            >
              <span className="w-0 grow truncate" title={item.name}>
                {item.name}
              </span>
              {item.value === value && <CheckIcon className="shrink-0 h-4 w-4" />}
            </div>
          ))}
        </div>
      </PortalToFollowElemContent>
    </PortalToFollowElem>
  );
};
export { SimpleSelect, PortalSelect };
export default React.memo(Select);
