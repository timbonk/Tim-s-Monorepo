'use client';

import { useState } from 'react';
import { useGetQAAttributes } from '../page.state';
import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { QAPriority, QAStatus } from '../types';
import { useGetFullName } from '@/hooks/auth/useGetFullName';
import { BodySmall } from '@/components/typography/brand';
import useIsUserInGiga from '@/hooks/auth/useIsGigaEmployee';
import { Switch } from '@/components/ui/switch';

interface CreateQATicketDialogProps {
  isOpen: boolean;
  onClose: () => void;
  onSubmit: (data: {
    agent_id: string;
    ticket_id: string;
    ticket_medium: string;
    reviewer_name: string;
    call_notes: string;
    priority: QAPriority;
    status: QAStatus;
    review_comments: string;
    is_giga_only?: boolean;
  }) => void;
  isLoading?: boolean;
  agent_id: string;
  ticket_id: string;
  ticket_medium: string;
}

export const CreateQATicketDialog = ({
  isOpen,
  onClose,
  onSubmit,
  isLoading = false,
  agent_id,
  ticket_id,
  ticket_medium,
}: CreateQATicketDialogProps) => {
  const currentUserName = useGetFullName(true);
  const isInGiga = useIsUserInGiga();
  const { data: qaAttributes } = useGetQAAttributes(ticket_medium);
  const [formData, setFormData] = useState({
    reviewer_name: currentUserName,
    call_notes: '',
    priority: QAPriority.P1_IMPORTANT,
    status: QAStatus.BACKLOG,
    review_comments: '',
    is_giga_only: false,
  });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    onSubmit({
      agent_id,
      ticket_id,
      ticket_medium,
      ...formData,
    });
  };

  const handleClose = () => {
    // Reset form data when closing
    setFormData({
      reviewer_name: currentUserName,
      call_notes: '',
      priority: QAPriority.P1_IMPORTANT,
      status: QAStatus.BACKLOG,
      review_comments: '',
      is_giga_only: false,
    });
    onClose();
  };

  return (
    <Dialog open={isOpen} onOpenChange={handleClose}>
      <DialogContent className="sm:max-w-[500px] max-h-[90vh] overflow-hidden flex flex-col">
        <DialogHeader className="flex-shrink-0">
          <DialogTitle>Create QA Ticket</DialogTitle>
          <BodySmall isSecondary={true}>
            Create a new QA ticket for manual review. Fill in the details below.
          </BodySmall>
        </DialogHeader>

        <form onSubmit={handleSubmit} className="flex flex-col flex-1 min-h-0">
          <div className="space-y-6 mt-4 flex-1 overflow-y-auto pr-4">
            {/* Reviewer Name */}
            <div className="space-y-2">
              <Label htmlFor="reviewer_name">Reviewer</Label>
              <Select
                value={formData.reviewer_name}
                onValueChange={(value) =>
                  setFormData((prev) => ({
                    ...prev,
                    reviewer_name: value,
                  }))
                }
              >
                <SelectTrigger className="bg-background-secondary">
                  <SelectValue placeholder="Select reviewer" />
                </SelectTrigger>
                <SelectContent>
                  {qaAttributes?.reviewers?.map((reviewer) => (
                    <SelectItem key={reviewer.user_id} value={reviewer.user_name}>
                      {reviewer.user_name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            {/* Priority */}
            <div className="space-y-2">
              <Label htmlFor="priority">Priority</Label>
              <Select
                value={formData.priority}
                onValueChange={(value) =>
                  setFormData((prev) => ({
                    ...prev,
                    priority: value as QAPriority,
                  }))
                }
              >
                <SelectTrigger className="bg-background-secondary">
                  <SelectValue placeholder="Select priority" />
                </SelectTrigger>
                <SelectContent>
                  {Object.values(QAPriority).map((priority) => (
                    <SelectItem key={priority} value={priority}>
                      {priority}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            {/* Status */}
            <div className="space-y-2">
              <Label htmlFor="status">Status</Label>
              <Select
                value={formData.status}
                onValueChange={(value) =>
                  setFormData((prev) => ({
                    ...prev,
                    status: value as QAStatus,
                  }))
                }
              >
                <SelectTrigger className="bg-background-secondary">
                  <SelectValue placeholder="Select status" />
                </SelectTrigger>
                <SelectContent>
                  {Object.values(QAStatus).map((status) => (
                    <SelectItem key={status} value={status}>
                      {status}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            {/* Call Notes */}
            <div className="space-y-2">
              <Label htmlFor="call_notes">Call Notes</Label>
              <Textarea
                id="call_notes"
                placeholder="Your summary of this call (optional)"
                value={formData.call_notes}
                onChange={(e) =>
                  setFormData((prev) => ({
                    ...prev,
                    call_notes: e.target.value,
                  }))
                }
                rows={3}
              />
            </div>

            {/* Review Comments */}
            <div className="space-y-2">
              <Label htmlFor="review_comments">Review Comments</Label>
              <Textarea
                id="review_comments"
                placeholder="Describe issue you're calling attention to (optional)"
                value={formData.review_comments}
                onChange={(e) =>
                  setFormData((prev) => ({
                    ...prev,
                    review_comments: e.target.value,
                  }))
                }
                rows={3}
              />
            </div>

            {/* Giga Only Toggle - Only show for Giga users */}
            {isInGiga && (
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <div className="space-y-1 flex-1 mr-4">
                    <Label htmlFor="is_giga_only">Giga Only</Label>
                    <BodySmall isSecondary={true}>
                      Mark this QA ticket as Giga-only. Non-Giga users won't see this ticket.
                    </BodySmall>
                  </div>
                  <Switch
                    id="is_giga_only"
                    checked={formData.is_giga_only}
                    onCheckedChange={(checked) =>
                      setFormData((prev) => ({
                        ...prev,
                        is_giga_only: checked,
                      }))
                    }
                  />
                </div>
              </div>
            )}
          </div>

          <DialogFooter className="flex-shrink-0 pt-6 mt-auto">
            <Button type="button" variant="outline" onClick={handleClose}>
              Cancel
            </Button>
            <Button type="submit" disabled={isLoading}>
              {isLoading ? 'Creating...' : 'Create QA Ticket'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
};
