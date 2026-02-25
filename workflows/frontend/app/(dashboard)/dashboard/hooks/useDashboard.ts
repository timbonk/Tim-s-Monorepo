import { useState } from 'react';

export const useDashboard = () => {
  const [openDropdown, setOpenDropdown] = useState<string | null>(null);

  const handleDropdownOpen = (dropdownName: string) => {
    setOpenDropdown(dropdownName);
  };

  const handleDropdownClose = () => {
    setOpenDropdown(null);
  };

  return {
    openDropdown,
    setOpenDropdown,
    handleDropdownOpen,
    handleDropdownClose,
  };
};
