import React from 'react';
import { Button } from '@/components/ui/button';
import {
  DropdownMenu,
  DropdownMenuTrigger,
  DropdownMenuContent,
  DropdownMenuItem,
} from '@/components/ui/dropdown-menu';
import { Wrench } from 'lucide-react';

interface InsightActionsDropdownProps {
  onCreate: () => void;
  onEdit: () => void;
  isVisible: boolean;
  isEditMode?: boolean;
  openDropdown: string | null;
  handleDropdownOpen: (dropdownId: string) => void;
  handleDropdownClose: () => void;
}

const InsightActionsDropdown: React.FC<InsightActionsDropdownProps> = ({
  onCreate,
  onEdit,
  isVisible,
  isEditMode = false,
  openDropdown,
  handleDropdownOpen,
  handleDropdownClose,
}) => {
  if (!isVisible) {
    return null;
  }

  const isOpen = openDropdown === 'insight-actions';

  const handleOpenChange = (open: boolean) => {
    if (open) {
      handleDropdownOpen('insight-actions');
    } else {
      handleDropdownClose();
    }
  };

  return (
    <DropdownMenu modal={false} open={isOpen} onOpenChange={handleOpenChange}>
      <DropdownMenuTrigger asChild>
        <Button size="sm" variant="none" className="p-2 rounded-full relative">
          <Wrench className="h-4 w-4" />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent className="w-48 rounded-md" sideOffset={6} align="end" alignOffset={0}>
        <DropdownMenuItem
          onClick={() => {
            onCreate();
            handleDropdownClose();
          }}
          className="cursor-pointer"
        >
          Create insight
        </DropdownMenuItem>
        {isEditMode && (
          <DropdownMenuItem
            onClick={() => {
              onEdit();
              handleDropdownClose();
            }}
            className="cursor-pointer"
          >
            Edit this insight
          </DropdownMenuItem>
        )}
      </DropdownMenuContent>
    </DropdownMenu>
  );
};

export default InsightActionsDropdown;
