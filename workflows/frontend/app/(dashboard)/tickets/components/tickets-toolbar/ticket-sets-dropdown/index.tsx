'use client';

import React, { useState, useCallback, useEffect, useMemo } from 'react';
import { ChevronsUpDown } from 'lucide-react';
import MagnifierIcon from '@/app/components/icons/nucleo/outline/magnifier';
import StickerSquareIcon from '@/app/components/icons/nucleo/outline/sticker-square';
import { useAtom, useAtomValue, useSetAtom } from 'jotai';
import { cn } from '@/lib/utils';
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover';
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '@/components/ui/alert-dialog';
import {
  selectedTicketSetIdAtom,
  ticketSetsAtom,
  ticketsTicketFilterAtom,
  selectedTicketAtom,
  selectedTicketIndexAtom,
} from '@/jotai/tickets';
import { globalTicketFilterAtom } from '@/jotai/dashboard';
import { DEFAULT_TICKETS_TABLE_FILTER } from '@/app/(dashboard)/dashboard/constants';
import { TicketSet } from '../../../types';
import { useTicketSets, useDeleteTicketSet } from '../../../page.state';
import CheckIcon from '@/app/components/icons/nucleo/outline/check';
import { DROPDOWN_ELEVATION_SHADOW } from '../constants';
import { TicketSetRow } from './TicketSetRow';
import { useQueryClient } from '@tanstack/react-query';

export interface TicketSetsDropdownProps {
  className?: string;
}

export const TicketSetsDropdown: React.FC<TicketSetsDropdownProps> = ({ className }) => {
  const [open, setOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [deleteDialogOpen, setDeleteDialogOpen] = useState(false);
  const [ticketSetToDelete, setTicketSetToDelete] = useState<TicketSet | null>(null);
  const queryClient = useQueryClient();

  const [selectedTicketSetId, setSelectedTicketSetId] = useAtom(selectedTicketSetIdAtom);
  const [ticketSets, setTicketSets] = useAtom(ticketSetsAtom);
  const globalTicketFilter = useAtomValue(globalTicketFilterAtom);
  const setTicketFilter = useSetAtom(ticketsTicketFilterAtom);
  const setSelectedTicket = useSetAtom(selectedTicketAtom);
  const setSelectedTicketIndex = useSetAtom(selectedTicketIndexAtom);

  const { data: ticketSetsData } = useTicketSets();
  const deleteMutation = useDeleteTicketSet();

  useEffect(() => {
    if (ticketSetsData?.ticket_sets) {
      setTicketSets(ticketSetsData.ticket_sets);

      if (selectedTicketSetId) {
        const isStillValid = ticketSetsData.ticket_sets.some(
          (set: TicketSet) => set.id === selectedTicketSetId,
        );
        if (!isStillValid) {
          setSelectedTicketSetId(null);
          setSelectedTicket(null);
          setSelectedTicketIndex(null);
          setTicketFilter({
            ...DEFAULT_TICKETS_TABLE_FILTER,
            ticket_medium: globalTicketFilter.ticket_medium,
            time_range: globalTicketFilter.time_range,
          });
        }
      }
    }
  }, [
    ticketSetsData,
    setTicketSets,
    selectedTicketSetId,
    setSelectedTicketSetId,
    setSelectedTicket,
    setSelectedTicketIndex,
    setTicketFilter,
    globalTicketFilter.ticket_medium,
    globalTicketFilter.time_range,
  ]);

  useEffect(() => {
    if (open) {
      setSearchQuery('');
    }
  }, [open]);

  const selectedSet = useMemo(
    () => ticketSets.find((s: TicketSet) => s.id === selectedTicketSetId),
    [ticketSets, selectedTicketSetId],
  );

  const filteredSets = useMemo(
    () =>
      ticketSets.filter(
        (s: TicketSet) =>
          s.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
          s.description?.toLowerCase().includes(searchQuery.toLowerCase()),
      ),
    [ticketSets, searchQuery],
  );

  const handleSelectSet = useCallback(
    (setId: string | null) => {
      setSelectedTicketSetId(setId);
      setSelectedTicket(null);
      setSelectedTicketIndex(null);
      setTicketFilter({
        ...DEFAULT_TICKETS_TABLE_FILTER,
        ticket_medium: globalTicketFilter.ticket_medium,
        time_range: globalTicketFilter.time_range,
      });
      setOpen(false);
    },
    [
      setSelectedTicketSetId,
      setSelectedTicket,
      setSelectedTicketIndex,
      setTicketFilter,
      globalTicketFilter,
    ],
  );

  const handleSelectAll = useCallback(() => handleSelectSet(null), [handleSelectSet]);
  const handleDeleteIntent = useCallback((ticketSet: TicketSet) => {
    setTicketSetToDelete(ticketSet);
    setDeleteDialogOpen(true);
  }, []);

  const handleDeleteConfirm = useCallback(() => {
    if (!ticketSetToDelete) return;

    const deletedSetId = ticketSetToDelete.id;
    deleteMutation.mutate(deletedSetId, {
      onSuccess: () => {
        setTicketSets((prev) => prev.filter((set) => set.id !== deletedSetId));
        queryClient.invalidateQueries({ queryKey: ['ticket.sets'] });

        if (selectedTicketSetId === deletedSetId) {
          setSelectedTicketSetId(null);
          setSelectedTicket(null);
          setSelectedTicketIndex(null);
          setTicketFilter({
            ...DEFAULT_TICKETS_TABLE_FILTER,
            ticket_medium: globalTicketFilter.ticket_medium,
            time_range: globalTicketFilter.time_range,
          });
        }

        setDeleteDialogOpen(false);
        setTicketSetToDelete(null);
      },
    });
  }, [
    ticketSetToDelete,
    deleteMutation,
    setTicketSets,
    queryClient,
    selectedTicketSetId,
    setSelectedTicketSetId,
    setSelectedTicket,
    setSelectedTicketIndex,
    setTicketFilter,
    globalTicketFilter.ticket_medium,
    globalTicketFilter.time_range,
  ]);

  const triggerLabel = selectedSet?.name ?? 'All tickets';

  return (
    <>
      <Popover open={open} onOpenChange={setOpen}>
        <PopoverTrigger asChild>
          <button
            type="button"
            className={cn(
              'flex items-center gap-1.5 h-7 pl-1 pr-1.5 py-1.5 rounded-lg shrink-0 overflow-hidden transition-colors hover:bg-black/[0.04]',
              className,
            )}
          >
            <div className="flex items-center justify-center size-5 rounded-md">
              <StickerSquareIcon className="size-3 text-[#202020]" width={12} height={12} />
            </div>
            <span className="text-xs font-medium leading-4 whitespace-nowrap text-[#202020]">
              {triggerLabel}
            </span>
            <ChevronsUpDown className="size-3 text-[#bbbbbb] shrink-0" />
          </button>
        </PopoverTrigger>

        <PopoverContent
          align="start"
          alignOffset={-4}
          sideOffset={6}
          className="w-[320px] p-0 border-0 bg-[#fcfcfc] rounded-lg overflow-hidden"
          style={{ boxShadow: DROPDOWN_ELEVATION_SHADOW }}
        >
          <div className="flex flex-col gap-2 py-2">
            <div className="px-1">
              <div className="flex items-center gap-2 h-7 px-1.5 py-1.5 rounded-lg">
                <div className="flex flex-1 items-center gap-2 min-w-0">
                  <div className="flex items-center justify-center size-5 rounded-md shrink-0">
                    <MagnifierIcon width={12} height={12} stroke="#202020" />
                  </div>
                  <input
                    autoFocus
                    type="text"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder="Search ticket sets"
                    className="flex-1 min-w-0 bg-transparent text-xs leading-4 text-[#202020] placeholder:text-[#8d8d8d] outline-none"
                  />
                </div>
              </div>
            </div>

            <div className="flex flex-col h-1 items-center justify-center w-full">
              <div
                className="w-full border-b border-black/[0.09]"
                style={{ borderBottomWidth: '0.75px' }}
              />
            </div>

            <div className="flex flex-col gap-2 px-1 max-h-[380px] overflow-y-auto">
              <button
                type="button"
                onClick={handleSelectAll}
                className={cn(
                  'flex items-center gap-3 h-7 pl-1 pr-2 py-1.5 rounded-lg w-full text-left transition-colors hover:bg-black/[0.04]',
                  !selectedTicketSetId && 'bg-black/[0.04]',
                )}
              >
                <div className="flex flex-1 items-center gap-2 min-w-0">
                  <div className="flex items-center justify-center size-5 rounded-md shrink-0">
                    <StickerSquareIcon className="size-3 text-[#202020]" width={12} height={12} />
                  </div>
                  <span className="text-[12px] font-medium leading-4 text-[#202020] truncate">
                    All tickets
                  </span>
                </div>
                {!selectedTicketSetId && (
                  <CheckIcon className="size-3 shrink-0" width={12} height={12} />
                )}
              </button>

              {filteredSets.map((ticketSet: TicketSet, index: number) => (
                <TicketSetRow
                  key={ticketSet.id}
                  ticketSet={ticketSet}
                  index={index}
                  isSelected={selectedTicketSetId === ticketSet.id}
                  onSelect={handleSelectSet}
                  onDelete={handleDeleteIntent}
                />
              ))}

              {searchQuery && filteredSets.length === 0 && (
                <div className="flex items-center justify-center h-16 text-xs text-[#8d8d8d]">
                  No ticket sets found
                </div>
              )}
            </div>
          </div>
        </PopoverContent>
      </Popover>

      <AlertDialog
        open={deleteDialogOpen}
        onOpenChange={(nextOpen) => {
          setDeleteDialogOpen(nextOpen);
          if (!nextOpen && !deleteMutation.isPending) {
            setTicketSetToDelete(null);
          }
        }}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Delete ticket set</AlertDialogTitle>
            <AlertDialogDescription>
              Delete {ticketSetToDelete ? `"${ticketSetToDelete.name}"` : 'this ticket set'}? This
              action cannot be undone.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel onClick={() => setTicketSetToDelete(null)}>Cancel</AlertDialogCancel>
            <AlertDialogAction
              onClick={handleDeleteConfirm}
              className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
              disabled={deleteMutation.isPending}
            >
              {deleteMutation.isPending ? 'Deleting...' : 'Delete'}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  );
};
