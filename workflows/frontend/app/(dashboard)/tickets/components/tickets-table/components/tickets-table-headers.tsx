import { TableHead, TableHeader, TableRow } from '@/components/ui/table';
import { stringToSentenceCase } from '@/lib/strings/stringToSentenceCase';

interface TicketsTableHeadersProps {
  tableItems: Record<string, any>;
}

export const TicketsTableHeaders = ({ tableItems }: TicketsTableHeadersProps) => {
  // TODO: Add header mapping from backend to control header order and dynamic columns for customers
  // const headerMapping = {
  // }

  const getHeaderName = (key: string, headerMapping?: Record<string, string>) => {
    if (headerMapping) {
      // TODO: using mapping to pass custom names from the backend
    }

    return key
      .replaceAll('_', ' ')
      .toLowerCase()
      .replace(/^\w/, (c) => c.toUpperCase());
  };

  return (
    <TableHeader>
      <TableRow className="bg-background-secondary">
        {Object.keys(tableItems).map((key, index) => {
          const withoutPeriodPrefix = key.includes('.') ? key.substring(key.indexOf('.') + 1) : key;

          return (
            <TableHead key={key} className={`w-[150px] ${index !== 0 ? 'text-center' : 'pl-4'}`}>
              {stringToSentenceCase(withoutPeriodPrefix)}
            </TableHead>
          );
        })}
      </TableRow>
    </TableHeader>
  );
};
