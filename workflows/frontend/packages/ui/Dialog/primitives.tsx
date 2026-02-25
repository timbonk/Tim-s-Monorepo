'use client';

import * as DialogPrimitive from '@radix-ui/react-dialog';
import React, { type ComponentPropsWithoutRef, type ElementRef, forwardRef } from 'react';

import { classNames } from '@/packages/styles/classNames';

import { ButtonProps } from '../Button';
import * as styles from './Dialog.css';

export const Root = DialogPrimitive.Root;
export const Trigger = DialogPrimitive.Trigger;
export const Portal = DialogPrimitive.Portal;

export const Close = forwardRef<HTMLButtonElement, ButtonProps>((props, ref) => {
  return (
    <DialogPrimitive.Close ref={ref} asChild {...props}>
      {props.children}
    </DialogPrimitive.Close>
  );
});
Close.displayName = 'Close';

export const Overlay = forwardRef<
  ElementRef<typeof DialogPrimitive.Overlay>,
  ComponentPropsWithoutRef<typeof DialogPrimitive.Overlay>
>(({ className, ...props }, ref) => (
  <DialogPrimitive.Overlay ref={ref} className={classNames(styles.overlay, className)} {...props} />
));
Overlay.displayName = DialogPrimitive.Overlay.displayName;

export const Content = forwardRef<
  ElementRef<typeof DialogPrimitive.Content>,
  ComponentPropsWithoutRef<typeof DialogPrimitive.Content>
>(({ className, ...props }, ref) => (
  <DialogPrimitive.Content ref={ref} className={classNames(styles.dialog, className)} {...props} />
));
Content.displayName = DialogPrimitive.Content.displayName;

export const Header = ({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) => (
  <div className={classNames(styles.header, className)} {...props} />
);
Header.displayName = 'Header';

export const Footer = ({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) => (
  <div className={classNames(styles.footer, className)} {...props} />
);
Footer.displayName = 'Footer';

export const Title = forwardRef<
  ElementRef<typeof DialogPrimitive.Title>,
  ComponentPropsWithoutRef<typeof DialogPrimitive.Title>
>(({ className, ...props }, ref) => (
  <DialogPrimitive.Title ref={ref} className={classNames(styles.title, className)} {...props} />
));
Title.displayName = DialogPrimitive.Title.displayName;
