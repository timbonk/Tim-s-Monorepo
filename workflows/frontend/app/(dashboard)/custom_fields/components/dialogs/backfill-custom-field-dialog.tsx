'use client';

import React, { useState } from 'react';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
} from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Label } from '@/components/ui/label';
import { Input } from '@/components/ui/input';
import { Checkbox } from '@/components/ui/checkbox';
import { CustomField, BackfillCustomFieldRequest } from '../../types';
import { useAtomValue } from 'jotai';
import { globalTicketFilterAtom } from '@/jotai/dashboard';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { MAX_CUSTOM_FIELD_BACKFILL } from '@/constants/custom_fields';
import { backfillCustomField } from '../../actions';
import { useToast } from '@/hooks/use-toast';

interface BackfillCustomFieldDialogProps {
  isOpen: boolean;
  onClose: () => void;
  customField: CustomField;
  onSubmit: (request: BackfillCustomFieldRequest) => void;
  isPending?: boolean;
}

interface PreviewResult {
  ticket_id: string;
  extracted_value?: any;
  error?: string;
  success: boolean;
}

interface PreviewStats {
  sampled: number;
  successful: number;
  failed: number;
  total_available: number;
}

const BackfillCustomFieldDialog = ({
  isOpen,
  onClose,
  customField,
  onSubmit,
  isPending = false,
}: BackfillCustomFieldDialogProps) => {
  const globalFilter = useAtomValue(globalTicketFilterAtom);
  const ticketMedium = globalFilter.ticket_medium;
  const [limit, setLimit] = useState<number>(20);
  const [overwrite, setOverwrite] = useState<boolean>(true);
  const [previewResults, setPreviewResults] = useState<PreviewResult[] | null>(null);
  const [previewStats, setPreviewStats] = useState<PreviewStats | null>(null);
  const [isLoadingPreview, setIsLoadingPreview] = useState(false);
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const { toast } = useToast();

  const handleTestPreview = async () => {
    if (!customField.id || !accessToken) return;

    setIsLoadingPreview(true);
    try {
      const result = await backfillCustomField(
        accessToken,
        {
          custom_field_id: customField.id,
          ticket_medium: ticketMedium,
          limit: Math.min(limit, 50), // Cap at 50 for preview
          overwrite,
        },
        true, // dry_run = true
      );

      if (result.preview && result.stats) {
        setPreviewResults(result.preview);
        setPreviewStats(result.stats);
        toast({
          title: 'Preview Complete',
          description: `Tested ${result.stats.sampled} tickets. ${result.stats.successful} successful, ${result.stats.failed} failed.`,
        });
      }
    } catch (error) {
      toast({
        title: 'Preview Failed',
        description: error instanceof Error ? error.message : 'Failed to preview extraction',
        variant: 'destructive',
      });
    } finally {
      setIsLoadingPreview(false);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!customField.id) return;

    onSubmit({
      custom_field_id: customField.id,
      ticket_medium: ticketMedium,
      limit,
      overwrite,
    });
  };

  const handleClose = () => {
    if (!isPending && !isLoadingPreview) {
      setPreviewResults(null);
      setPreviewStats(null);
      onClose();
    }
  };

  return (
    <Dialog open={isOpen} onOpenChange={handleClose}>
      <DialogContent className="sm:max-w-[800px] max-h-[90vh] flex flex-col">
        <DialogHeader className="flex-shrink-0">
          <DialogTitle>Backfill Custom Field</DialogTitle>
        </DialogHeader>
        <form onSubmit={handleSubmit} className="flex flex-col flex-1 min-h-0">
          <div className="flex-1 overflow-y-auto space-y-4 py-4 px-1">
            <div className="space-y-2">
              <Label>Field Name</Label>
              <div className="text-sm text-muted-foreground">{customField.name}</div>
            </div>

            <div className="space-y-2">
              <Label>Ticket Medium</Label>
              <div className="text-sm text-muted-foreground capitalize">{ticketMedium}</div>
              <p className="text-xs text-muted-foreground">
                Using the currently selected ticket medium from your filters
              </p>
            </div>

            <div className="space-y-2">
              <Label htmlFor="limit">
                Sample Size (max 50 for preview, {MAX_CUSTOM_FIELD_BACKFILL} for backfill)
              </Label>
              <Input
                id="limit"
                type="number"
                min={1}
                max={MAX_CUSTOM_FIELD_BACKFILL}
                value={limit}
                onChange={(e) => setLimit(parseInt(e.target.value) || limit)}
                disabled={isPending || isLoadingPreview}
              />
              <p className="text-xs text-muted-foreground">
                For preview: capped at 50 tickets. For full backfill: up to{' '}
                {MAX_CUSTOM_FIELD_BACKFILL}
              </p>
            </div>

            <div className="flex items-center space-x-2">
              <Checkbox
                id="overwrite"
                checked={overwrite}
                onCheckedChange={(checked) => setOverwrite(checked === true)}
                disabled={isPending || isLoadingPreview}
              />
              <Label htmlFor="overwrite" className="text-sm font-normal cursor-pointer">
                Overwrite existing values
              </Label>
            </div>
            <p className="text-xs text-muted-foreground">
              If unchecked, only tickets without this field will be updated
            </p>

            {/* Preview Results */}
            {previewResults && previewStats && (
              <div className="mt-4 space-y-3 border-t pt-4">
                <div className="flex items-center justify-between flex-wrap gap-2">
                  <h3 className="font-semibold text-sm">Preview Results</h3>
                  <div className="text-sm text-muted-foreground">
                    {previewStats.successful}/{previewStats.sampled} successful
                  </div>
                </div>

                <div className="space-y-2 max-h-[300px] overflow-y-auto border rounded-md p-2 bg-muted/30">
                  {previewResults.map((result, idx) => (
                    <div
                      key={idx}
                      className="text-sm p-3 border rounded-md bg-background hover:bg-accent/50 transition-colors"
                    >
                      <div className="flex flex-col sm:flex-row sm:items-start gap-2">
                        <div className="font-mono text-xs text-muted-foreground flex-shrink-0 break-all sm:break-normal">
                          {result.ticket_id}
                        </div>
                        <div className="flex-1 sm:text-right min-w-0">
                          {result.success ? (
                            <div className="font-semibold text-green-600 break-words">
                              {(() => {
                                const val = result.extracted_value;
                                if (!val) return 'null';
                                // Check each value type explicitly (using != null to catch null/undefined but not false/0)
                                if (val.string_val != null) return JSON.stringify(val.string_val);
                                if (val.number_val != null) return JSON.stringify(val.number_val);
                                if (val.boolean_val != null) return JSON.stringify(val.boolean_val);
                                if (val.json_val != null) return JSON.stringify(val.json_val);
                                return JSON.stringify(val);
                              })()}
                            </div>
                          ) : (
                            <div className="text-xs text-destructive break-words">
                              Error: {result.error}
                            </div>
                          )}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>

                {previewStats.total_available > previewStats.sampled && (
                  <p className="text-xs text-muted-foreground">
                    Total {previewStats.total_available} tickets match your filters
                  </p>
                )}
              </div>
            )}
          </div>

          <DialogFooter className="flex-shrink-0 flex-col sm:flex-row gap-2 pt-4 border-t">
            <Button
              type="button"
              variant="outline"
              onClick={handleClose}
              disabled={isPending || isLoadingPreview}
              className="w-full sm:w-auto"
            >
              Cancel
            </Button>
            <Button
              type="button"
              variant="secondary"
              onClick={handleTestPreview}
              disabled={isPending || isLoadingPreview || !customField.id}
              className="w-full sm:w-auto"
            >
              {isLoadingPreview ? 'Testing...' : 'Test Preview'}
            </Button>
            <Button
              type="submit"
              disabled={isPending || isLoadingPreview || !customField.id}
              className="w-full sm:w-auto"
            >
              {isPending
                ? 'Starting...'
                : `Run Backfill${previewStats ? ` (${previewStats.total_available} tickets)` : ''}`}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
};

export default BackfillCustomFieldDialog;
