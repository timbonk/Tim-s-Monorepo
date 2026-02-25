import * as React from 'react';
import { cn } from '@/lib/utils';
import { motion } from 'framer-motion';
import { Body, BodySmall } from '../typography/brand';

interface SwitchTextProps extends React.HTMLAttributes<HTMLDivElement> {
  checked: boolean;
  onCheckedChange: (checked: boolean) => void;
  label?: string;
  className?: string;
  disabled?: boolean;
}

export const SwitchText = React.forwardRef<HTMLDivElement, SwitchTextProps>(
  ({ checked = false, onCheckedChange, label, className, disabled = false, ...props }, ref) => {
    // Use a ref to track if component is mounted to prevent unwanted updates
    const isMounted = React.useRef(false);

    // Use a ref to store the click handler
    const handleSwitchToggle = React.useCallback(
      (e: React.MouseEvent) => {
        // Prevent the event from propagating to parent elements
        e.preventDefault();
        e.stopPropagation();

        if (disabled) return;

        // Only update if mounted
        if (isMounted.current) {
          onCheckedChange(!checked);
        }
      },
      [checked, disabled, onCheckedChange],
    );

    // Set mounted on effect
    React.useEffect(() => {
      isMounted.current = true;
      return () => {
        isMounted.current = false;
      };
    }, []);

    return (
      <div
        className="flex items-center space-x-3"
        // Create an isolation boundary for clicks
        onClick={(e) => e.stopPropagation()}
      >
        <div
          className={cn(
            'relative flex h-8 w-[150px] cursor-pointer items-center rounded-md p-1 transition-colors bg-hover',
            disabled && 'cursor-not-allowed opacity-50',
            className,
          )}
          onClick={handleSwitchToggle}
          ref={ref}
          {...props}
        >
          <motion.div
            className={`absolute h-6 rounded-md shadow-sm ${checked ? 'bg-green-900/80' : 'bg-white/10'}`}
            initial={false}
            animate={{
              x: checked ? '72px' : '2px',
              width: '45%',
            }}
            transition={{ type: 'spring', stiffness: 500, damping: 30 }}
          />
          <span
            className={cn(
              'z-10 flex h-full w-1/2 items-center justify-center text-sm font-medium transition-colors',
              !checked ? 'text-primary' : 'text-secondary',
            )}
          >
            Disabled
          </span>
          <span
            className={cn(
              'z-10 flex h-full w-1/2 items-center justify-center text-sm font-medium transition-colors',
              checked ? 'text-primary' : 'text-secondary',
            )}
          >
            Enabled
          </span>
        </div>
        {label && <Body isSecondary={disabled}>{label}</Body>}
      </div>
    );
  },
);

SwitchText.displayName = 'SwitchText';
