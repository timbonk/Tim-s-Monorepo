'use client';

import { KBDocument, KnowledgeBase, DocumentFilter, KBDocumentsTaskStatus } from '../../../types';
import { DocumentSheet } from '../knowledge-base-detail-sheet/document-detail-sheet';
import { RootState } from '@/app/state';
import { setKnowledgeBases } from '@/app/state/knowledgeBaseSlice';
import { useState, useEffect, useCallback } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import debounce from 'lodash/debounce';
import { DOCUMENTS_TABLE } from '../../../constants';
import { useDocuments, useDeleteDocuments, useUpdateDocument } from '../../../page.state';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { DynamicTable } from '@/components/tables/DynamicTable';
import { TicketCell } from '@/app/(dashboard)/tickets/components/tickets-table/components/ticket-cell';
import { File } from 'lucide-react';
import { SearchBar } from '@/app/(dashboard)/tickets/components/SearchBar';
import { UploadModal } from '../upload-jsonl';
import { BodySmall } from '@/components/typography/brand';
import { EditKnowledgeBaseModal } from '../knowledge-base-edit-modal';
import { updateKnowledgeBase } from '../../../actions';
import { OptionalDeleteButton } from './components/table-delete-modal';
import { toast } from 'sonner';
import { useQueryClient } from '@tanstack/react-query';
import { activeKnowledgeBaseTaskStatusAtom } from '@/jotai/knowledgeBase';

interface DocumentsTableProps {
  kb?: KnowledgeBase;
}

export type SortField = 'title' | 'updated_at' | 'source';
export type SortDirection = 'asc' | 'desc';

// Define the document table row type
interface DocumentTableRow {
  // select: { isSelected: boolean; onSelect: (checked: boolean) => void };
  title: string;
  source: string;
  tags: string[];
  _original: KBDocument;
}

export const DocumentsTable = ({ kb }: DocumentsTableProps) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const dispatch = useDispatch();
  const queryClient = useQueryClient();

  const [searchTerm, setSearchTerm] = useState('');
  const [selectedTags, setSelectedTags] = useState<string[]>([]);
  const [currentPage, setCurrentPage] = useState(1);
  const [rowsPerPage, setRowsPerPage] = useState<number>(
    DOCUMENTS_TABLE.INITIAL_PAGINATION.items_per_page,
  );
  const [sortField, setSortField] = useState<SortField>(DOCUMENTS_TABLE.SORT_FIELD);
  const [sortDirection, setSortDirection] = useState<SortDirection>(DOCUMENTS_TABLE.SORT_DIRECTION);
  const [selectedDocument, setSelectedDocument] = useState<KBDocument | null>(null);
  const [selectedDocIds, setSelectedDocIds] = useState<string[]>([]);

  const knowledgeBases = useSelector((state: RootState) => state.knowledge_base.knowledge_bases);
  const taskStatus = useAtomValue(activeKnowledgeBaseTaskStatusAtom);

  // Set up a filter - provide a default empty filter when kb is undefined
  const filter: DocumentFilter = {
    search_term: searchTerm,
    selected_tags: selectedTags,
    page: currentPage,
    items_per_page: rowsPerPage,
    sort_field: sortField,
    sort_direction: sortDirection,
  };

  // Always call the hooks, but use the enabled option to conditionally run the query
  const { data, isLoading, isFetching } = useDocuments(kb?.id || '', filter);
  const deleteDocumentsMutation = useDeleteDocuments(kb?.id || '');
  const updateDocumentMutation = useUpdateDocument(kb?.id || '');

  const documents = data?.documents || [];
  const pagination = data?.pagination || DOCUMENTS_TABLE.INITIAL_PAGINATION;

  const debouncedSearch = useCallback(
    debounce((value: string) => {
      setSearchTerm(value);
      setCurrentPage(1);
    }, DOCUMENTS_TABLE.SEARCH_DEBOUNCE_MS),
    [],
  );

  const handleSearch = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      const value = e.target.value;
      setSearchTerm(value);
      setCurrentPage(1);

      if (!value.trim()) {
        setSearchTerm('');
      } else {
        debouncedSearch(value);
      }
    },
    [debouncedSearch],
  );

  // Clean up debounce on unmount
  useEffect(() => {
    return () => {
      debouncedSearch.cancel();
    };
  }, [debouncedSearch]);

  const handleSort = useCallback(
    (field: string) => {
      setCurrentPage(1);
      if (sortField === (field as SortField)) {
        setSortDirection((prev) => (prev === 'asc' ? 'desc' : 'asc'));
      } else {
        setSortField(field as SortField);
        setSortDirection('asc');
      }
    },
    [sortField, sortDirection],
  );

  const handleRowClick = (doc: KBDocument) => {
    if (!kb) return;
    setSelectedDocument(doc);
  };

  const handleSaveDocument = async (updatedDoc: KBDocument) => {
    if (!kb || !accessToken) return;
    try {
      const savedDoc = await updateDocumentMutation.mutateAsync({
        document: updatedDoc,
        accessToken,
      });

      dispatch(
        setKnowledgeBases({
          knowledgeBases: knowledgeBases.map((k) => ({
            ...k,
            documents: k.documents.map((doc) => (doc.id === savedDoc.id ? savedDoc : doc)),
          })),
        }),
      );
      setSelectedDocument(savedDoc);
      toast.success('Document updated successfully.');
    } catch (error) {
      console.error('Failed to update document:', error);
      toast.error('Failed to update document.');
      throw error;
    }
  };

  const handleSelectAll = (checked: boolean) => {
    if (!kb) return;

    if (checked) {
      // Add current page documents to existing selections
      const currentPageDocIds = documents.map((doc) => doc.id);
      setSelectedDocIds((prev) => Array.from(new Set([...prev, ...currentPageDocIds])));
    } else {
      // Only remove currently visible documents from selection
      const currentPageDocIds = documents.map((doc) => doc.id);
      setSelectedDocIds((prev) => prev.filter((id) => !currentPageDocIds.includes(id)));
    }
  };

  const handleSelectDocument = (docId: string, checked: boolean) => {
    if (!kb) return;
    setSelectedDocIds((prev) => (checked ? [...prev, docId] : prev.filter((id) => id !== docId)));
  };

  const handleDeleteSelected = () => {
    if (!kb || !accessToken || !selectedDocIds.length) return;

    deleteDocumentsMutation.mutate(
      { documentIds: selectedDocIds, accessToken },
      {
        onSuccess: () => {
          toast.success(
            `Successfully deleted ${selectedDocIds.length} document${selectedDocIds.length > 1 ? 's' : ''}.`,
          );
          setSelectedDocIds([]);
          setCurrentPage(1);
        },
        onError: (error) => {
          toast.error(
            `Unable to delete the document${selectedDocIds.length > 1 ? 's' : ''} selected.`,
          );
          console.error('Failed to delete documents:', error);
        },
      },
    );
  };

  // Transform documents data for DynamicTable
  const tableData: DocumentTableRow[] = documents.map((doc) => {
    return {
      id: doc.id,
      title: doc.title,
      source: doc.source,
      tags: doc.tags,
      _original: doc,
    };
  });

  // Handle rows per page change - properly typed
  const handleRowsPerPageChange = (rows: number) => {
    setRowsPerPage(rows);
  };

  async function handleSave(updatedKb: KnowledgeBase) {
    if (!kb?.id) return;
    try {
      await updateKnowledgeBase(accessToken as string, updatedKb);

      // Invalidate knowledge base queries to trigger a refresh
      queryClient.invalidateQueries({
        queryKey: ['knowledge.bases'],
        exact: false,
      });

      // Invalidate documents for this specific knowledge base
      queryClient.invalidateQueries({
        queryKey: ['knowledge.documents', kb.id],
        exact: false,
      });

      toast.success('Knowledge base updated successfully.');
    } catch (error) {
      console.error('Failed to update knowledge base:', error);
      toast.error('Failed to update knowledge base');
    }
  }

  const renderHeaderSection = () => {
    return (
      <div>
        <div className="h-14 flex items-start">
          <span className="flex items-center mt-1">
            {kb?.description ? (
              <BodySmall isSecondary={true}>{kb.description}</BodySmall>
            ) : isLoading ? (
              <BodySmall isSecondary={true}>Loading knowledge base details...</BodySmall>
            ) : (
              <BodySmall isSecondary={true} className="italic">
                Give your knowledge base a description here...
              </BodySmall>
            )}
            {kb && <EditKnowledgeBaseModal kb={kb} onSave={handleSave} />}
          </span>
        </div>
        <div className="flex justify-between w-full">
          <div className="relative w-1/3">
            <SearchBar
              value={searchTerm}
              onChange={(value) => {
                handleSearch({
                  target: { value },
                } as React.ChangeEvent<HTMLInputElement>);
              }}
              onSearch={() => {}}
              placeholder="Search document by title, source, or content..."
            />
          </div>
          <div>
            {selectedDocIds?.length > 0 ? (
              <OptionalDeleteButton
                handleDeleteSelected={handleDeleteSelected}
                selectedDocIds={selectedDocIds}
              />
            ) : kb ? (
              <UploadModal kb={kb} />
            ) : null}
          </div>
        </div>
      </div>
    );
  };

  return (
    <div className="flex justify-between">
      <div className="h-[calc(100vh-60px)] w-full">
        <DynamicTable
          data={tableData}
          columns={[
            {
              key: 'title',
              header: 'Title',
              width: '33.33%',
            },
            {
              key: 'source',
              header: 'Source',
              width: '33.33%',
            },
            {
              key: 'tags',
              header: 'Tags',
              width: '33.33%',
            },
          ]}
          headerSection={renderHeaderSection()}
          isLoading={isLoading}
          isFetching={isFetching || taskStatus === KBDocumentsTaskStatus.PROCESSING}
          onRowClick={(item) => handleRowClick(item._original)}
          sortableColumns={['title', 'source']}
          sortField={sortField}
          sortDirection={sortDirection}
          onSort={handleSort}
          copyableColumns={['title']}
          externalLinkColumns={['source']}
          primaryColumns={['title']}
          CellComponent={TicketCell}
          selectionEnabled={!!kb}
          selectedIds={selectedDocIds}
          onSelectAll={tableData?.length > 0 ? handleSelectAll : undefined}
          onSelectItem={handleSelectDocument}
          pagination={
            documents.length > 0
              ? {
                  currentPage: pagination.page,
                  totalPages: pagination.total_pages,
                  rowsPerPage: pagination.items_per_page,
                  onPageChange: setCurrentPage,
                  onRowsPerPageChange: handleRowsPerPageChange,
                  totalFiltered: pagination.total,
                  entitySingular: 'document',
                  entityPlural: 'documents',
                }
              : null
          }
          emptyState={{
            header: kb ? 'No documents found' : 'Loading knowledge base...',
            description: kb
              ? 'Upload documents to your knowledge base to get started...'
              : 'Please wait while we load your knowledge base details.',
            icon: File,
          }}
        />
      </div>

      {kb && selectedDocument && (
        <DocumentSheet
          document={selectedDocument}
          knowledgeBaseId={kb.id}
          open={!!selectedDocument}
          onOpenChange={() => setSelectedDocument(null)}
          onSave={handleSaveDocument}
        />
      )}
    </div>
  );
};
