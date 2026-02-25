'use client';

import { Slot } from '@radix-ui/react-slot';
import { assignInlineVars } from '@vanilla-extract/dynamic';
import React, { type ButtonHTMLAttributes, forwardRef, ReactNode } from 'react';

import { classNames } from '@/packages/styles/classNames';
import { tokens } from '@/packages/styles/tokens.css';
import { preventDefault } from '@/packages/utils';

import { IconCircularLoaderFill24 } from '../Icons';
import { Flex, FlexItem } from '../Layout/Flex';
import { Tooltip } from '../Tooltip/Tooltip';
import * as styles from './Button.css';
import { buttonRadiusTokens, buttonSizeTokens, buttonVariantTokens } from './Button.tokens';

export type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  asChild?: boolean;
  loading?: boolean;
  disableWhileLoading?: boolean;
  disabled?: boolean;
  disableReason?: ReactNode;
  tooltip?: ReactNode;
  size?: keyof typeof buttonSizeTokens;
  variant?: keyof typeof buttonVariantTokens;
  radius?: keyof typeof buttonRadiusTokens;
  leftAddOn?: ReactNode;
  leftIcon?: ReactNode;
  rightAddOn?: ReactNode;
  rightIcon?: ReactNode;
  isPlain?: boolean;
};

const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  (
    {
      className,
      size = 'md',
      variant = 'default',
      radius = 'default',
      asChild = false,
      leftIcon,
      rightIcon,
      leftAddOn,
      rightAddOn,
      children,
      disabled,
      disableReason,
      tooltip,
      loading,
      disableWhileLoading,
      isPlain,
      onClick,
      style,
      ...props
    },
    ref,
  ) => {
    const Comp = asChild ? Slot : 'button';
    const buttonClassName = isPlain ? '' : styles.button;

    const isDisabled = Boolean(disabled) || Boolean(disableWhileLoading && loading);
    const variantTokens = buttonVariantTokens[variant][isDisabled ? 'disabled' : 'normal'];
    const sizeTokens = buttonSizeTokens[size];
    const radiusTokens = buttonRadiusTokens[radius];

    const leftContent = (
      <>
        {loading && (leftIcon || !rightIcon) ? (
          <IconCircularLoaderFill24
            className={classNames(styles.icon, 'animate-spin')}
            aria-label="Loading"
            data-slot="icon"
          />
        ) : leftIcon ? (
          <Slot className={styles.icon} data-slot="icon">
            {leftIcon}
          </Slot>
        ) : null}
        {!leftIcon && leftAddOn ? <Slot data-slot="add-on">{leftAddOn}</Slot> : null}
      </>
    );

    const rightContent = (
      <>
        {!rightIcon && rightAddOn ? <Slot data-slot="add-on">{rightAddOn}</Slot> : null}
        {loading && rightIcon && !leftIcon ? (
          <IconCircularLoaderFill24
            className={classNames(styles.icon, 'animate-spin')}
            aria-label="Loading"
            data-slot="icon"
          />
        ) : rightIcon ? (
          <Slot className={styles.icon} data-slot="icon">
            {rightIcon}
          </Slot>
        ) : null}
      </>
    );

    const buttonContent = (
      <>
        {leftContent}
        {children && (
          <FlexItem grow={1} data-slot="content">
            {children}
          </FlexItem>
        )}
        {rightContent}
      </>
    );

    const inlineVars = assignInlineVars({
      ...variantTokens,
      ...sizeTokens,
      ...radiusTokens,
    });

    const button = (
      <Comp
        ref={ref}
        {...props}
        onClick={isDisabled ? preventDefault : onClick}
        className={classNames(buttonClassName, 'squircle', className)}
        data-disabled={isDisabled}
        aria-disabled={isDisabled}
        style={{
          ...(isPlain ? {} : inlineVars),
          ...(style || {}),
        }}
      >
        {asChild ? children : buttonContent}
      </Comp>
    );

    const disableMessage = isDisabled && disableReason;
    const tooltipContent =
      tooltip || disableMessage ? (
        <Flex vertical gap={tokens.spacing.x5}>
          {tooltip && <FlexItem>{tooltip}</FlexItem>}
          {disableMessage && <FlexItem>{disableMessage}</FlexItem>}
        </Flex>
      ) : null;

    if (tooltipContent) {
      return <Tooltip tooltip={tooltipContent}>{button}</Tooltip>;
    }

    return button;
  },
);
Button.displayName = 'Button';

export { Button };
