import { TicketMedium } from '../tickets/types';
import { QATicketFilters, QASortField, QASortOrder } from './types';

// Default QA ticket filter
export const DEFAULT_QA_TICKET_FILTER: QATicketFilters = {
  page: 1,
  items_per_page: 10,
  sort_by: QASortField.CREATED_AT,
  sort_order: QASortOrder.DESC,
  ticket_medium: TicketMedium.VOICE,
};
