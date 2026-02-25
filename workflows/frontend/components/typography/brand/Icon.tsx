import React from 'react';
import { twMerge } from 'tailwind-merge';

export interface IconProps {
  icon: React.ReactElement;
  className?: string;
  size?: 'xs' | 'sm' | 'md' | 'lg' | 'xl';
}

const sizeClasses = {
  xs: 'h-3 w-3', // INACTIVE - REMOVE COMMENT AFTER FIRST USE
  sm: 'h-3 w-3', // ACTIVE
  md: 'h-4 w-4', // INACTIVE - REMOVE COMMENT AFTER FIRST USE
  lg: 'h-5 w-5', // ACTIVE
  xl: 'h-6 w-6', // INACTIVE - REMOVE COMMENT AFTER FIRST USE
};

export const Icon: React.FC<IconProps> = ({ icon, className = '', size = 'sm' }) => {
  return React.cloneElement(icon, {
    className: twMerge(sizeClasses[size], 'text-muted-foreground', className, icon.props.className),
  });
};

// Helper function to create an icon with text layout
export interface WithIconProps {
  icon: React.ReactElement;
  children: React.ReactNode;
  iconPosition?: 'left' | 'right';
  iconClassName?: string;
  iconSize?: 'xs' | 'sm' | 'md' | 'lg' | 'xl';
  className?: string;
}

export const WithIcon: React.FC<WithIconProps> = ({
  icon,
  children,
  iconPosition = 'left',
  iconClassName = '',
  iconSize = 'sm',
  className = '',
}) => {
  return (
    <span className={twMerge('flex items-center gap-2', className)}>
      {iconPosition === 'left' && <Icon icon={icon} className={iconClassName} size={iconSize} />}
      {children}
      {iconPosition === 'right' && <Icon icon={icon} className={iconClassName} size={iconSize} />}
    </span>
  );
};
