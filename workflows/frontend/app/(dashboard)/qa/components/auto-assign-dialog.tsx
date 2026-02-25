'use client';

import { useState } from 'react';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogFooter,
  DialogTitle,
} from '@/components/ui/dialog';
import { Label } from '@/components/ui/label';
import { Input } from '@/components/ui/input';
import { Button } from '@/components/ui/button';
import { AutoAssignPayload } from '../types';
import { BodySmall } from '@/components/typography/brand';
import { formatISO } from 'date-fns';
import { useGetQAAttributes } from '../page.state';
import { useAtomValue } from 'jotai';
import { globalTicketFilterAtom } from '@/jotai/dashboard';
import FilterDropdown from '@/components/ui/FilterDropdown';

interface Props {
  isOpen: boolean;
  onClose: () => void;
  onSubmit: (payload: AutoAssignPayload) => void;
  isLoading?: boolean;
}

export const AutoAssignDialog = ({ isOpen, onClose, onSubmit, isLoading = false }: Props) => {
  const [numTickets, setNumTickets] = useState(10);
  const today = formatISO(new Date(), { representation: 'date' });
  const [fromDate, setFromDate] = useState(today);
  const [toDate, setToDate] = useState<string>(today);
  // Auto-detect the user's timezone once; no need to expose it in the UI
  const timezone = Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC';
  const globalFilter = useAtomValue(globalTicketFilterAtom);
  const { data: qaAttributes } = useGetQAAttributes(globalFilter.ticket_medium);

  const [agentTemplateIds, setAgentTemplateIds] = useState<string[]>([]);
  const [selectedReviewers, setSelectedReviewers] = useState<string[]>([]);

  // Local dropdown control for FilterDropdown
  const [openDropdown, setOpenDropdown] = useState<string | null>(null);

  const handleDropdownOpen = (id: string) => setOpenDropdown(id);
  const handleDropdownClose = () => setOpenDropdown(null);

  const handleSubmit = () => {
    if (numTickets <= 0 || selectedReviewers.length === 0) return;
    const payload: AutoAssignPayload = {
      num_tickets: numTickets,
      reviewer_ids: selectedReviewers,
      from_date: fromDate,
      to_date: toDate,
      timezone,
      ticket_medium: globalFilter.ticket_medium,
      agent_template_ids: agentTemplateIds.length ? agentTemplateIds : undefined,
    };
    onSubmit(payload);
  };

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent className="sm:max-w-[600px] max-h-[90vh] overflow-hidden flex flex-col">
        <DialogHeader>
          <DialogTitle>Populate QA Tickets</DialogTitle>
          <BodySmall isSecondary>
            Select criteria below and the system will create &amp; assign QA tickets.
          </BodySmall>
        </DialogHeader>

        <div className="flex flex-col gap-4 overflow-y-auto pr-2 pt-2 flex-1">
          <div className="grid grid-cols-1 gap-4">
            {/* Num tickets */}
            <div className="space-y-2">
              <Label>Number of tickets</Label>
              <Input
                type="number"
                min={1}
                value={numTickets}
                onChange={(e) => setNumTickets(Number(e.target.value))}
              />
            </div>
            {/* Medium selection removed – using global filter */}
          </div>

          {/* Reviewers */}
          <div className="space-y-2">
            <FilterDropdown
              label="Reviewers"
              options={
                qaAttributes?.reviewers?.map((r) => ({
                  label: r.user_name,
                  value: r.user_id,
                })) || []
              }
              selectedOptions={selectedReviewers}
              onOptionToggle={(id) => {
                setSelectedReviewers((prev) =>
                  prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id],
                );
              }}
              allowMultiple={true}
              selectAllOption={false}
              onSelectAllToggle={() => {}}
              openDropdown={openDropdown}
              handleDropdownOpen={handleDropdownOpen}
              handleDropdownClose={handleDropdownClose}
              loading={false}
            />
          </div>

          {/* Dates */}
          <div className="grid grid-cols-2 gap-4">
            <div className="space-y-2">
              <Label>From date</Label>
              <Input type="date" value={fromDate} onChange={(e) => setFromDate(e.target.value)} />
            </div>
            <div className="space-y-2">
              <Label>To date</Label>
              <Input type="date" value={toDate} onChange={(e) => setToDate(e.target.value)} />
            </div>
          </div>

          {/* Timezone is auto-detected and hidden from the user */}
        </div>

        <DialogFooter>
          <Button variant="outline" onClick={onClose} disabled={isLoading}>
            Cancel
          </Button>
          <Button
            onClick={handleSubmit}
            disabled={isLoading || numTickets < 1 || !selectedReviewers.length}
          >
            {isLoading ? 'Populating...' : 'Populate'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};
