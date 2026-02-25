'use client';

import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
} from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import CodeEditor from '@/components/inputs/CodeEditor';
import { useMemo } from 'react';
import {
  DEFAULT_INITIALIZATION_VALUES_DESCRIPTION,
  DEFAULT_INITIALIZATION_VALUES_HEADER,
} from '../../constants';
import { BodySmall } from '@/components/typography/brand';

interface ViewDefaultsDialogProps {
  isOpen: boolean;
  onClose: () => void;
  values?: Record<string, any> | null;
}

const ViewDefaultsDialog = ({ isOpen, onClose, values }: ViewDefaultsDialogProps) => {
  const jsonValue = useMemo(() => {
    if (!values || Object.keys(values || {}).length === 0) return '{}';
    try {
      return JSON.stringify(values, null, 2);
    } catch {
      return '{}';
    }
  }, [values]);

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent className="sm:max-w-[700px] max-h-[90vh] flex flex-col">
        <DialogHeader className="border-b pb-3">
          <DialogTitle>{DEFAULT_INITIALIZATION_VALUES_HEADER}</DialogTitle>
          <BodySmall isSecondary={true}>{DEFAULT_INITIALIZATION_VALUES_DESCRIPTION}</BodySmall>
        </DialogHeader>
        <div className="py-4 flex-1 overflow-hidden">
          <div className="h-[50vh]">
            <CodeEditor
              value={jsonValue}
              onChange={() => {}}
              language="json"
              className="h-full"
              disabled={true}
            />
          </div>
        </div>
        <DialogFooter className="border-t pt-3">
          <Button onClick={onClose} variant="outline">
            Close
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export default ViewDefaultsDialog;
