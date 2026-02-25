import React from 'react';
import FilterDropdown from '@/components/ui/FilterDropdown';
import { useTickets } from '@/app/(dashboard)/tickets/hooks/useTicketsTable';
import { TicketsTableView } from '../../../types';

interface TicketsTableViewPickerProps {
  value?: string;
  onChange: (value: string) => void;
  options: TicketsTableView[];
  isLoading?: boolean;
}

const TicketsTableViewPicker: React.FC<TicketsTableViewPickerProps> = ({
  value,
  onChange,
  options,
  isLoading = false,
}) => {
  const { handleDropdownOpen, handleDropdownClose, openDropdown } = useTickets();

  return (
    <FilterDropdown
      label="View"
      options={options.map((view) => ({
        label: view.name,
        value: view.id,
      }))}
      selectedOptions={[value || '']}
      onOptionToggle={(selectedValue) => {
        if (selectedValue !== value) {
          onChange(selectedValue);
        }
      }}
      allowMultiple={false}
      openDropdown={openDropdown}
      handleDropdownOpen={handleDropdownOpen}
      handleDropdownClose={handleDropdownClose}
      loading={isLoading}
      showSearch={false}
      showSelectedValue={true}
      triggerClassName="w-auto"
      onlyOption={options?.length === 1}
      disableTruncation={true}
    />
  );
};

export default TicketsTableViewPicker;
