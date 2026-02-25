'use client';

import { useEffect } from 'react';
import { Toaster as Sonner, toast } from 'sonner';

type ToasterProps = React.ComponentProps<typeof Sonner>;

const Toaster = ({ ...props }: ToasterProps) => {
  // Effect to add document-wide click listener to dismiss toasts
  useEffect(() => {
    const handleClick = () => {
      // Dismiss all toasts when any click happens
      toast.dismiss();
    };

    // Listen for button clicks specifically
    const handleButtonClick = (e: MouseEvent) => {
      if (e.target instanceof HTMLButtonElement) {
        toast.dismiss();
      }
    };

    // Add the listeners
    document.addEventListener('click', handleClick);
    document.addEventListener('click', handleButtonClick);

    // Clean up
    return () => {
      document.removeEventListener('click', handleClick);
      document.removeEventListener('click', handleButtonClick);
    };
  }, []);

  return (
    <Sonner
      theme="light"
      className="toaster group"
      toastOptions={{
        classNames: {
          toast:
            'group toast group-[.toaster]:bg-background group-[.toaster]:text-primary group-[.toaster]:border-border group-[.toaster]:shadow-lg',
          description: 'group-[.toast]:text-secondary',
          actionButton: 'group-[.toast]:bg-primary group-[.toast]:text-primary',
          cancelButton: 'group-[.toast]:bg-muted group-[.toast]:text-primary',
        },
      }}
      {...props}
    />
  );
};

export { Toaster };
