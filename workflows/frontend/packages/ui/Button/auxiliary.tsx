import React, { forwardRef } from 'react';

import { tokens } from '@/packages/styles/tokens.css';

import { IconChevronDownOutline12, IconChevronExpandYOutline12 } from '../Icons';
import { Button, ButtonProps } from './Button';

export const DropdownButton = forwardRef<HTMLButtonElement, ButtonProps>((props, ref) => {
  const isDisabled = Boolean(props.disabled) || Boolean(props.disableWhileLoading && props.loading);

  return (
    <Button
      ref={ref}
      {...(props as ButtonProps)}
      rightIcon={
        <IconChevronDownOutline12
          color={
            !props.variant || props.variant === 'default'
              ? isDisabled
                ? tokens.colors.base10
                : tokens.colors.base8
              : tokens.colors.gray8a
          }
        />
      }
    />
  );
});
DropdownButton.displayName = 'DropdownButton';

export const PopoverButton = forwardRef<HTMLButtonElement, ButtonProps>((props, ref) => {
  const isDisabled = Boolean(props.disabled) || Boolean(props.disableWhileLoading && props.loading);

  return (
    <Button
      ref={ref}
      {...props}
      rightIcon={
        <IconChevronExpandYOutline12
          color={
            !props.variant || props.variant === 'default'
              ? isDisabled
                ? tokens.colors.base10
                : tokens.colors.base8
              : tokens.colors.gray8a
          }
        />
      }
    />
  );
});
PopoverButton.displayName = 'PopoverButton';

export const PlainButton = forwardRef<HTMLButtonElement, ButtonProps>((props, ref) => {
  return (
    <Button ref={ref} {...props} asChild isPlain>
      {props.children}
    </Button>
  );
});
PlainButton.displayName = 'PlainButton';

export const IconButton = forwardRef<HTMLButtonElement, ButtonProps>(
  ({ children, ...props }, ref) => {
    return <Button ref={ref} {...props} size="icon" rightIcon={children} />;
  },
);
IconButton.displayName = 'IconButton';
