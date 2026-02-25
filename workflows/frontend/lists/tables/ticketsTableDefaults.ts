import { TicketMedium } from '@/app/(dashboard)/tickets/types';
import {
  voiceDefaultPrimaryColumns,
  chatDefaultPrimaryColumns,
  emailDefaultPrimaryColumns,
} from './defaultPrimaryColumns/ticketsTable';
import {
  voiceDefaultHeaderMapping,
  chatDefaultHeaderMapping,
  emailDefaultHeaderMapping,
} from './defaultHeaderMapping/ticketsTable';
import {
  voiceDefaultCopyableColumns,
  chatDefaultCopyableColumns,
  emailDefaultCopyableColumns,
} from './defaultCopyableColumns/ticketsTable';
import {
  voiceDefaultInternalLinkColumns,
  chatDefaultInternalLinkColumns,
  emailDefaultInternalLinkColumns,
} from './defaultInternalLinks/ticketsTable';
import {
  voiceDefaultSortableColumns,
  chatDefaultSortableColumns,
  emailDefaultSortableColumns,
} from './defaultSortableColumns/ticketsTable';

export const getTicketsTableDefaults = (ticketMedium: TicketMedium) => {
  switch (ticketMedium) {
    case TicketMedium.VOICE:
      return {
        primaryColumns: voiceDefaultPrimaryColumns,
        headerMapping: voiceDefaultHeaderMapping,
        copyableColumns: voiceDefaultCopyableColumns,
        internalLinkColumns: voiceDefaultInternalLinkColumns,
        sortableColumns: voiceDefaultSortableColumns,
      };
    case TicketMedium.CHAT:
      return {
        primaryColumns: chatDefaultPrimaryColumns,
        headerMapping: chatDefaultHeaderMapping,
        copyableColumns: chatDefaultCopyableColumns,
        internalLinkColumns: chatDefaultInternalLinkColumns,
        sortableColumns: chatDefaultSortableColumns,
      };
    case TicketMedium.EMAIL:
      return {
        primaryColumns: emailDefaultPrimaryColumns,
        headerMapping: emailDefaultHeaderMapping,
        copyableColumns: emailDefaultCopyableColumns,
        internalLinkColumns: emailDefaultInternalLinkColumns,
        sortableColumns: emailDefaultSortableColumns,
      };
    default:
      return {
        primaryColumns: chatDefaultPrimaryColumns,
        headerMapping: chatDefaultHeaderMapping,
        copyableColumns: chatDefaultCopyableColumns,
        internalLinkColumns: chatDefaultInternalLinkColumns,
        sortableColumns: chatDefaultSortableColumns,
      };
  }
};
