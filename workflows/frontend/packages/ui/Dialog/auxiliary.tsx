'use client';

import React, { ReactNode, useState } from 'react';
import { createRoot } from 'react-dom/client';

import { Callable } from '@/packages/types';
import { usePersistentCallback } from '@/packages/utils';

import { Dialog, type DialogProps } from './Dialog';

export enum DialogResult {
  cancel = 'cancel',
  confirm = 'confirm',
}

type ConfirmationDialogProps = Omit<
  DialogProps,
  'trigger' | 'open' | 'defaultOpen' | 'onOpenChange' | 'footer' | 'closable'
> & {
  footer: (closeDialog: (result?: DialogResult) => void) => ReactNode;
  onClose?: Callable;
};

const ConfirmationDialog = ({ footer, onClose, ...dialogProps }: ConfirmationDialogProps) => {
  const [open, setOpen] = useState(true);

  const closeDialog = usePersistentCallback((result?: DialogResult) => {
    setOpen(false);
    onClose?.(result);
  });

  return <Dialog {...dialogProps} open={open} footer={footer(closeDialog)} closable={false} />;
};

/**
 * Opens a confirmation dialog from non-React code.
 *
 * The dialog can be closed only through the footer callback.
 * Resolves with the selected `DialogResult`, or `undefined` outside browser environments.
 */
export const openConfirmationDialog = (options: Omit<ConfirmationDialogProps, 'onClose'>) => {
  return new Promise<DialogResult | undefined>((resolve) => {
    if (typeof window !== 'object') {
      resolve(undefined);
      return;
    }

    const holder = document.createElement('div');
    const root = createRoot(holder);
    document.body.appendChild(holder);

    const onClose = (result?: DialogResult) => {
      resolve(result);
      root.unmount();
      holder.remove();
    };

    root.render(<ConfirmationDialog {...options} onClose={onClose} />);
  });
};
