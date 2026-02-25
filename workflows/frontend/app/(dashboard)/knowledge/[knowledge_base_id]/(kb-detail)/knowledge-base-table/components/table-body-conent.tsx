import { KBDocument } from '../../../../types';
import { CheckboxCell } from '@/app/(dashboard)/knowledge/shared/table-cells/checkbox-cell';
import { SourceCell } from '@/app/(dashboard)/knowledge/shared/table-cells/source-cell';
import { TagsCell } from '@/app/(dashboard)/knowledge/shared/table-cells/tags-cell';
import { TitleCell } from '@/app/(dashboard)/knowledge/shared/table-cells/title-cell';
import { UpdatedAtCell } from '@/app/(dashboard)/knowledge/shared/table-cells/updated-at-cell';
import { TableBody, TableRow } from '@/components/ui/table';

interface TableBodyProps {
  paginatedDocuments: KBDocument[];
  selectedDocIds: string[];
  handleSelectDocument: (docId: string, checked: boolean) => void;
  handleRowClick: (doc: KBDocument) => void;
  handleLinkClick: (e: React.MouseEvent<HTMLAnchorElement>, url: string) => void;
}

export const TableBodyContent = ({
  paginatedDocuments,
  selectedDocIds,
  handleSelectDocument,
  handleRowClick,
  handleLinkClick,
}: TableBodyProps) => {
  return (
    <TableBody>
      {paginatedDocuments.map((doc) => (
        /* Row container with hover effect and click handler */
        <TableRow
          key={doc.id}
          className="hover:bg-muted/50 transition-colors cursor-pointer h-12"
          onClick={() => handleRowClick(doc)}
        >
          {/* Checkbox cell for individual document selection */}
          <CheckboxCell
            title={doc.title}
            checked={selectedDocIds.includes(doc.id)}
            onCheckedChange={(checked) => handleSelectDocument(doc.id, checked)}
          />

          {/* Document title cell */}
          <TitleCell title={doc.title} />

          {/* Source URL cell with link handling */}
          <SourceCell source={doc.source} onLinkClick={handleLinkClick} />

          {/* Tags cell */}
          <TagsCell tags={doc.tags} />

          {/* Last updated timestamp cell */}
          <UpdatedAtCell date={doc.updated_at} />
        </TableRow>
      ))}
    </TableBody>
  );
};
