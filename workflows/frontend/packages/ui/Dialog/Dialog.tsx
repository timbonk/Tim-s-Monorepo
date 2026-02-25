import React from 'react';

import { classNames } from '@/packages/styles/classNames';

import { IconButton } from '../Button';
import { IconXmarkOutline12 } from '../Icons/Icons';
import * as styles from './Dialog.css';
import * as DialogPrimitives from './primitives';

export type DialogProps = {
  /** Optional trigger element rendered as child of Radix `Trigger`. */
  trigger?: React.ReactNode;
  /** Dialog header title. */
  title: React.ReactNode;
  /** Dialog body content. */
  content: React.ReactNode;
  /** Dialog footer content or footer render function with close wrapper helper. */
  footer:
    | React.ReactNode
    | ((withClose: (children: React.ReactElement) => React.ReactElement) => React.ReactNode);
  /** Controls whether overlay/escape/header-close can dismiss the dialog. */
  closable?: boolean;
  /** Controls whether content is rendered in a portal. */
  portalled?: boolean;
  /** Radix modal mode toggle. */
  modal?: boolean;
  /** Controlled open state. */
  open?: boolean;
  /** Uncontrolled initial open state. */
  defaultOpen?: boolean;
  /** Open state change handler. */
  onOpenChange?: (open: boolean) => void;
  /** Callback fired before auto focus on open. */
  onOpenAutoFocus?: React.ComponentPropsWithoutRef<
    typeof DialogPrimitives.Content
  >['onOpenAutoFocus'];
  /** Callback fired before auto focus is returned on close. */
  onCloseAutoFocus?: React.ComponentPropsWithoutRef<
    typeof DialogPrimitives.Content
  >['onCloseAutoFocus'];
};

/**
 * Wrapper around Radix Dialog with shared layout and styles.
 */
export const Dialog = ({
  trigger,
  title,
  content,
  footer,
  closable = true,
  portalled = true,
  modal = true,
  open,
  defaultOpen,
  onOpenChange,
  onOpenAutoFocus,
  onCloseAutoFocus,
}: DialogProps) => {
  const showFooter = Boolean(footer);
  const Portal = portalled ? DialogPrimitives.Portal : React.Fragment;

  const withClose = (children: React.ReactElement) => {
    return <DialogPrimitives.Close>{children}</DialogPrimitives.Close>;
  };

  return (
    <DialogPrimitives.Root
      modal={modal}
      open={open}
      defaultOpen={defaultOpen}
      onOpenChange={onOpenChange}
    >
      {trigger ? <DialogPrimitives.Trigger asChild>{trigger}</DialogPrimitives.Trigger> : null}
      <Portal>
        <DialogPrimitives.Overlay />
        <DialogPrimitives.Content
          onOpenAutoFocus={onOpenAutoFocus}
          onCloseAutoFocus={onCloseAutoFocus}
          onPointerDownOutside={closable ? undefined : (event) => event.preventDefault()}
          onEscapeKeyDown={closable ? undefined : (event) => event.preventDefault()}
        >
          <DialogPrimitives.Header data-slot="header">
            <DialogPrimitives.Title data-slot="title">{title}</DialogPrimitives.Title>
            {closable
              ? withClose(
                  <IconButton
                    aria-label="Close"
                    variant="ghost"
                    className={classNames(styles.headerClose)}
                  >
                    <IconXmarkOutline12 />
                  </IconButton>,
                )
              : null}
          </DialogPrimitives.Header>

          <div className={classNames(styles.content)} data-slot="content">
            {content}
          </div>

          {showFooter ? (
            <DialogPrimitives.Footer data-slot="footer">
              {footer instanceof Function ? footer(withClose) : footer}
            </DialogPrimitives.Footer>
          ) : null}
        </DialogPrimitives.Content>
      </Portal>
    </DialogPrimitives.Root>
  );
};
