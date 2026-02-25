import React from 'react';
import { Button } from '@/components/ui/button';

export interface PercentileButtonProps {
  label: string;
  isSelected: boolean;
  onClick: () => void;
  disabled?: boolean;
}

const PercentileButton: React.FC<PercentileButtonProps> = ({
  label,
  isSelected,
  onClick,
  disabled,
}) => (
  <Button
    variant={isSelected ? 'default' : 'outline'}
    onClick={onClick}
    type="button"
    disabled={disabled}
    className="flex-1"
  >
    {label}
  </Button>
);

export default PercentileButton;
