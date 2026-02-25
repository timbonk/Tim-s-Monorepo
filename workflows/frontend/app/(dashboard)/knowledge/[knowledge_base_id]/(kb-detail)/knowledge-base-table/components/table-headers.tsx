import { KBDocument } from '../../../../types';
import { SortField } from '../knowledge-base-table';
import { Checkbox } from '@/components/ui/checkbox';
import { TableHeader, TableHead, TableRow } from '@/components/ui/table';
import { ArrowUpDown } from 'lucide-react';

interface TableHeadersProps {
  paginatedDocuments: KBDocument[];
  selectedDocIds: string[];
  handleSelectAll: (checked: boolean) => void;
  handleSort: (field: SortField) => void;
}

export const TableHeaders = ({
  paginatedDocuments,
  selectedDocIds,
  handleSelectAll,
  handleSort,
}: TableHeadersProps) => {
  return (
    <TableHeader>
      <TableRow className="bg-muted/50 p-0 m-0 h-10">
        {/* Checkbox column for bulk selection */}
        <TableHead className="font-semibold max-w-[50px] w-[5%] p-0 text-base pl-2">
          <div className="flex items-center justify-center h-10">
            <Checkbox
              checked={
                paginatedDocuments.length > 0 &&
                paginatedDocuments.every((doc) => selectedDocIds.includes(doc.id))
              }
              onCheckedChange={handleSelectAll}
            />
          </div>
        </TableHead>

        {/* Title column */}
        <TableHead className="font-semibold text-base w-[35%]">
          <div className="flex items-center h-10 whitespace-nowrap">
            <span className="mr-2">Title</span>
            <SortButton onSort={() => handleSort('title')} />
          </div>
        </TableHead>

        {/* Source column */}
        <TableHead className="font-semibold text-base w-[20%]">
          <div className="flex items-center h-10 whitespace-nowrap">
            <span className="mr-2">Source</span>
            <SortButton onSort={() => handleSort('source')} />
          </div>
        </TableHead>

        {/* Tags column */}
        <TableHead className="font-semibold text-base w-[25%]">
          <div className="flex items-center h-10">
            <span className="whitespace-nowrap mx-2">Tags</span>
          </div>
        </TableHead>

        {/* Last Updated column */}
        <TableHead className="font-semibold text-base w-[15%] whitespace-nowrap pr-4">
          <div className="flex items-center h-10 whitespace-nowrap">
            <span className="mr-2">Last Updated</span>
            <SortButton onSort={() => handleSort('updated_at')} />
          </div>
        </TableHead>
      </TableRow>
    </TableHeader>
  );
};

const SortButton = ({ onSort }: { onSort: () => void }) => {
  return (
    <button
      className="border border-transparent hover:border-muted-foreground/50 hover:text-primary p-1 rounded-sm"
      onClick={onSort}
    >
      <ArrowUpDown className="w-4 h-4" />
    </button>
  );
};
