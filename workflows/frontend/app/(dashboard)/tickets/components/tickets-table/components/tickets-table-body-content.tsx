import { ChatTicket, VoiceTicket, EmailTicket } from '../../../types';
import { TableRowsLoader } from '@/app/components/tables/TableRowsLoader';
import { TableBody, TableRow } from '@/components/ui/table';
import { TicketCell } from './ticket-cell';

type TicketType = ChatTicket | VoiceTicket | EmailTicket;

interface TicketsTableBodyContentProps {
  rows: Record<string, any>[];
  modalItems: TicketType[];
  handleRowClick: (ticket: TicketType, index: number) => void;
  isLoadingMore: boolean;
  containerHeight: number;
}

export const TicketsTableBodyContent = ({
  rows,
  modalItems,
  handleRowClick,
  isLoadingMore,
  containerHeight,
}: TicketsTableBodyContentProps) => {
  if (isLoadingMore) {
    return <TableRowsLoader containerHeight={containerHeight} />;
  }

  return (
    <TableBody>
      {rows.map((row, index) => {
        return (
          <TableRow
            key={index}
            className="hover:bg-neutral-100/5 transition-colors cursor-pointer h-12"
            onClick={() => handleRowClick(modalItems[index], index)}
          >
            {Object.keys(row).map((key, columnIndex) => (
              <TicketCell
                key={columnIndex}
                value={row[key as keyof (ChatTicket | VoiceTicket | EmailTicket)]}
                cellKey={key}
                rowIndex={index}
                columnIndex={columnIndex}
              />
            ))}
          </TableRow>
        );
      })}
    </TableBody>
  );
};
