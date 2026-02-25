import { EmptyCard } from '@/app/components/cards/emptyCard';
import { KBDocument } from '../../../../types';
import { SortField } from '../knowledge-base-table';
import { TableBodyContent } from './table-body-conent';
import { TableHeaders } from './table-headers';
import { Table } from '@/components/ui/table';
import { File } from 'lucide-react';

interface KnowledgeBaseDocsTableProps {
  paginatedDocuments: KBDocument[];
  selectedDocIds: string[];
  handleSelectAll: (checked: boolean) => void;
  handleSort: (field: SortField) => void;
  handleSelectDocument: (docId: string, checked: boolean) => void;
  handleRowClick: (doc: KBDocument) => void;
  handleLinkClick: (e: React.MouseEvent<HTMLAnchorElement>, url: string) => void;
}

export const KnowledgeBaseDocsTableBody = ({
  paginatedDocuments,
  selectedDocIds,
  handleSelectAll,
  handleSort,
  handleSelectDocument,
  handleRowClick,
  handleLinkClick,
}: KnowledgeBaseDocsTableProps) => {
  if (paginatedDocuments?.length === 0) {
    return (
      <EmptyCard
        className="h-full rounded-xl"
        header="No documents found"
        description="Upload documents to your knowledge base to get started...
"
        icon={File}
      />
    );
  }

  return (
    <Table className="w-full table-fixed">
      <TableHeaders
        paginatedDocuments={paginatedDocuments}
        selectedDocIds={selectedDocIds}
        handleSelectAll={handleSelectAll}
        handleSort={handleSort}
      />
      <TableBodyContent
        paginatedDocuments={paginatedDocuments}
        selectedDocIds={selectedDocIds}
        handleSelectDocument={handleSelectDocument}
        handleRowClick={handleRowClick}
        handleLinkClick={handleLinkClick}
      />
    </Table>
  );
};
