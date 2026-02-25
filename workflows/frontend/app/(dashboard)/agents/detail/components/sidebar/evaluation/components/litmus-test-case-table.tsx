import { TestCase } from '@/app/(dashboard)/agents/types';
import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';
import { useState, useEffect, useMemo } from 'react';
import { Loader2 } from 'lucide-react';
import { TextContainer } from '@/components/containers/TextContainer';
import { Heading5 } from '@/components/typography/brand';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { deleteTestCase, runLitmusTests, copyTestCases } from '@/app/(dashboard)/agents/actions';
import DeleteTestCaseDialog from './delete-test-case-dialog';
import CopyTestCasesDialog from './copy-test-cases-dialog';
import useIsMemberRole from '@/hooks/auth/useIsMemberRole';
import { DynamicTable } from '@/components/tables/DynamicTable';
import { stringToSentenceCase } from '@/lib/strings/stringToSentenceCase';
import { TicketCell } from '@/app/(dashboard)/tickets/components/tickets-table/components/ticket-cell';
import { selectedAgentAtom, selectedChannelAtom } from '@/jotai/agents';
import { toast } from 'sonner';
import TestCaseDialog from './test-case-dialog';
import { MultiSelectDropdown } from '@/components/ui/MultiSelectDropdownMenu';
import { FilterPanel } from '@/components/ui/filter-panel';
import { BadgeListCell } from './badge-list-cell';

interface LitmusTestCaseTableProps {
  testCases: TestCase[];
  isLoading: boolean;
  onTestCaseDeleted?: () => void;
  onTestCaseUpdated?: () => void;
  pagination?: {
    currentPage: number;
    totalPages: number;
    rowsPerPage: number;
    onPageChange: (page: number) => void;
    onRowsPerPageChange: (rows: number) => void;
  };
}

// Custom cell component that uses BadgeListCell for tags, TicketCell for everything else
const TestCaseCell = (props: any) => {
  if (props.cellKey === 'tags' && Array.isArray(props.value)) {
    return (
      <BadgeListCell
        items={props.value}
        columnIndex={props.columnIndex}
        style={props.style}
        copyable={props.copyable}
      />
    );
  }
  return <TicketCell {...props} />;
};

const LitmusTestCaseTable = ({
  testCases,
  isLoading,
  onTestCaseDeleted,
  onTestCaseUpdated,
  pagination,
}: LitmusTestCaseTableProps) => {
  const isMember = useIsMemberRole();
  const [expandedTestCaseId, setExpandedTestCaseId] = useState<string | null>(null);
  const [isRunAllLoading, setIsRunAllLoading] = useState(false);
  const [isRunSelectedLoading, setIsRunSelectedLoading] = useState(false);
  const [testCaseToDelete, setTestCaseToDelete] = useState<TestCase | null>(null);
  const [isDeleteDialogOpen, setIsDeleteDialogOpen] = useState(false);
  const [isCopyDialogOpen, setIsCopyDialogOpen] = useState(false);
  const [isCreateOpen, setIsCreateOpen] = useState(false);
  const [tagFilter, setTagFilter] = useState<string[]>([]);

  // Selection state for multi-run
  const [selectedIds, setSelectedIds] = useState<string[]>([]);

  const selectedAgent = useAtomValue(selectedAgentAtom);
  const channel = useAtomValue(selectedChannelAtom);
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const agentId = selectedAgent?.id;

  // Compute unique tags from current list
  const uniqueTags = useMemo(() => {
    return Array.from(
      new Set((testCases || []).flatMap((tc) => tc.tags || []).filter(Boolean)),
    ).sort();
  }, [testCases]);

  // Function to run all test cases
  const runAllTestCases = async (testCaseIds?: string[]) => {
    if (!agentId || !accessToken) {
      toast.error('Missing context to run tests.');
      return;
    }
    if (testCases.length === 0) {
      toast.error('There are no test cases to run.');
      return;
    }

    setIsRunAllLoading(true);
    try {
      const idsToRun = testCaseIds || testCases.map((tc) => tc.id);
      const response = await runLitmusTests({
        accessToken: accessToken,
        agentId: agentId,
        testCaseIds: idsToRun,
        channel: channel,
      });

      toast.success(response.message || 'All test cases scheduled successfully');
    } catch (error) {
      const message =
        error instanceof Error
          ? error.message
          : 'An error occurred while scheduling the test cases';
      toast.error(message);
    } finally {
      setIsRunAllLoading(false);
    }
  };

  // Function to run only selected test cases
  const runSelectedTestCases = async () => {
    if (!agentId || !accessToken) {
      toast.error('Missing context to run tests.');
      return;
    }
    if (selectedIds.length === 0) {
      toast.error('Please select at least one test case.');
      return;
    }

    setIsRunSelectedLoading(true);
    try {
      const response = await runLitmusTests({
        accessToken: accessToken,
        agentId: agentId,
        testCaseIds: selectedIds,
        channel: channel,
      });
      toast.success(response.message || 'Selected test cases scheduled successfully');
      setSelectedIds([]);
    } catch (error) {
      const message =
        error instanceof Error
          ? error.message
          : 'An error occurred while scheduling the selected test cases';
      toast.error(message);
    } finally {
      setIsRunSelectedLoading(false);
    }
  };

  // Function to handle test case deletion
  const handleDeleteTestCase = async () => {
    if (!testCaseToDelete || !accessToken) return;

    try {
      await deleteTestCase(accessToken, testCaseToDelete.id);
      toast.success('The test case has been successfully deleted.');

      if (onTestCaseDeleted) {
        onTestCaseDeleted();
      }
    } catch (error) {
      toast.error('Failed to delete test case. Please try again.');
    } finally {
      setIsDeleteDialogOpen(false);
      setTestCaseToDelete(null);
    }
  };

  // Function to handle test case copying
  const handleCopyTestCases = async (destinationTemplateId: string) => {
    if (!selectedAgent || !selectedAgent.agent_template || !accessToken || selectedIds.length === 0)
      return;

    try {
      const sourceTemplateId = selectedAgent.agent_template.id;
      const response = await copyTestCases(
        accessToken,
        sourceTemplateId,
        destinationTemplateId,
        selectedIds,
      );
      toast.success(response.message || 'Test cases copied successfully');
      setSelectedIds([]);
      if (onTestCaseUpdated) {
        onTestCaseUpdated();
      }
    } catch (error) {
      const message =
        error instanceof Error ? error.message : 'Failed to copy test cases. Please try again.';
      toast.error(message);
    }
  };

  // Filter by selected tags (any-match), then sort by created_at (newest first)
  const filteredTestCases = useMemo(() => {
    return tagFilter.length
      ? testCases.filter((tc) => (tc.tags || []).some((t) => tagFilter.includes(t)))
      : testCases;
  }, [testCases, tagFilter]);

  const sortedTestCases = useMemo(() => {
    return [...filteredTestCases].sort((a, b) => {
      const aTime = a?.created_at ? new Date(a.created_at).getTime() : 0;
      const bTime = b?.created_at ? new Date(b.created_at).getTime() : 0;
      return bTime - aTime;
    });
  }, [filteredTestCases]);

  // Navigation logic for expanded test case dialog
  const expandedTestCase = expandedTestCaseId
    ? testCases.find((tc) => tc.id === expandedTestCaseId)
    : null;

  // Clean up expandedTestCaseId if the test case no longer exists
  useEffect(() => {
    if (expandedTestCaseId && !expandedTestCase) {
      setExpandedTestCaseId(null);
    }
  }, [expandedTestCaseId, expandedTestCase]);

  const navigationState = useMemo(() => {
    if (!expandedTestCaseId) return { hasPreviousTestCase: false, hasNextTestCase: false, idx: -1 };

    const idx = sortedTestCases.findIndex((tc) => tc.id === expandedTestCaseId);
    const hasPreviousTestCase = idx > 0;
    const hasNextTestCase = idx >= 0 && idx < sortedTestCases.length - 1;

    return { hasPreviousTestCase, hasNextTestCase, idx };
  }, [expandedTestCaseId, sortedTestCases]);

  const navigateToPrevious = () => {
    if (!navigationState.hasPreviousTestCase || navigationState.idx < 1) return;
    setExpandedTestCaseId(sortedTestCases[navigationState.idx - 1].id);
  };

  const navigateToNext = () => {
    if (!navigationState.hasNextTestCase || navigationState.idx < 0) return;
    setExpandedTestCaseId(sortedTestCases[navigationState.idx + 1].id);
  };

  const { hasPreviousTestCase, hasNextTestCase } = navigationState;

  const tableData = sortedTestCases.map((testCase) => {
    // Format version display: "Draft" for drafts, "v1", "v2", etc. for committed
    const versionDisplay = testCase.version != null ? `v${testCase.version}` : 'Draft';

    const baseData = {
      id: testCase.id,
      name: testCase.name,
      version: versionDisplay,
      description: testCase.description,
      tags: testCase.tags || [],
      created_at: testCase.created_at,
      originalData: testCase,
    };

    if (!isMember) {
      return {
        ...baseData,
        actions: {
          onDelete: (e: React.MouseEvent) => {
            e.stopPropagation();
            setTestCaseToDelete(testCase);
            setIsDeleteDialogOpen(true);
          },
          deleteText: 'Delete',
        },
      };
    }

    return baseData;
  });

  // Define column configuration
  const columnConfig: Record<
    string,
    { width?: string; isHidden?: boolean; isDataHidden?: boolean }
  > = {
    id: { isDataHidden: true },
    name: { width: '220px' },
    version: { width: '80px' },
    description: { width: '320px' },
    tags: { width: '260px' },
    created_at: { width: '200px' },
    actions: { width: '80px', isHidden: true },
  };

  // Define columns for the DynamicTable
  const columns = Object.keys(tableData[0] || {})
    .filter((key) => key !== 'originalData' && key !== 'id')
    .map((key) => {
      const config = columnConfig[key] || {};
      return {
        key,
        header: stringToSentenceCase(key),
        ...config,
      };
    });

  return (
    <TextContainer variant="heading-5" isForm={true}>
      <div className="flex justify-between items-center">
        <Heading5 subheader={'Manage and run test cases for your agent'} isBorder={false}>
          Test Cases
        </Heading5>
        <div className="ml-auto flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => setIsCreateOpen(true)}
            disabled={isMember}
          >
            New Test Case
          </Button>
          {selectedIds.length > 0 && (
            <>
              <Button
                variant="outline"
                size="sm"
                onClick={() => setIsCopyDialogOpen(true)}
                disabled={isMember}
              >
                Copy to Agent
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={runSelectedTestCases}
                disabled={isLoading || isRunSelectedLoading || isMember}
              >
                {isRunSelectedLoading ? (
                  <>
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                    Running...
                  </>
                ) : (
                  'Run Selected'
                )}
              </Button>
            </>
          )}
          <Button
            variant="default"
            size="sm"
            onClick={() => runAllTestCases(sortedTestCases.map((tc) => tc.id))}
            disabled={isLoading || isRunAllLoading || sortedTestCases.length === 0 || isMember}
          >
            {isRunAllLoading ? (
              <>
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                Running...
              </>
            ) : (
              'Run All'
            )}
          </Button>
          {uniqueTags.length > 0 && (
            <FilterPanel
              activeFilterCount={tagFilter.length}
              resetTicketFilter={() => setTagFilter([])}
            >
              <div className="space-y-2">
                <div className="text-xs text-secondary">Tags</div>
                <MultiSelectDropdown
                  label="Filter Tags"
                  options={uniqueTags.map((t) => ({
                    label: t,
                    value: t,
                  }))}
                  selectedValues={tagFilter}
                  onChange={setTagFilter}
                />
              </div>
            </FilterPanel>
          )}
        </div>
      </div>
      <div className="mt-4 border-t border-border pt-4">
        {isLoading ? (
          <div className="space-y-4">
            <Skeleton className="h-10 w-full" />
            <Skeleton className="h-10 w-full" />
            <Skeleton className="h-10 w-full" />
          </div>
        ) : (
          <div className="flex flex-col flex-grow h-[calc(100vh-200px)]">
            <DynamicTable
              className="h-full"
              data={tableData}
              columns={columns}
              stickyHeader={false}
              copyableColumns={['name', 'description']}
              isLoading={isLoading}
              isFetching={false}
              primaryColumns={['name', 'description']}
              selectionEnabled={!isMember}
              selectedIds={selectedIds}
              idField={'id'}
              onSelectAll={(checked) =>
                setSelectedIds(checked ? sortedTestCases.map((tc) => tc.id) : [])
              }
              onSelectItem={(id, checked) =>
                setSelectedIds((prev) =>
                  checked ? Array.from(new Set([...prev, id])) : prev.filter((x) => x !== id),
                )
              }
              onRowClick={(row) => {
                const testCase = row.originalData as TestCase;
                setExpandedTestCaseId(testCase.id);
              }}
              CellComponent={TestCaseCell}
              pagination={
                pagination
                  ? {
                      ...pagination,
                      entitySingular: 'test case',
                      entityPlural: 'test cases',
                    }
                  : null
              }
              emptyState={{
                header: 'No test cases found',
                description: 'Create your first test case to start testing your agent',
              }}
            />
          </div>
        )}
      </div>
      <DeleteTestCaseDialog
        isOpen={isDeleteDialogOpen}
        onOpenChange={setIsDeleteDialogOpen}
        onConfirm={handleDeleteTestCase}
        testName={testCaseToDelete?.name}
      />
      <CopyTestCasesDialog
        isOpen={isCopyDialogOpen}
        onOpenChange={setIsCopyDialogOpen}
        onConfirm={handleCopyTestCases}
        testCaseCount={selectedIds.length}
      />
      <TestCaseDialog
        mode="create"
        isOpen={isCreateOpen}
        onOpenChange={setIsCreateOpen}
        onCreated={onTestCaseUpdated}
      />
      {expandedTestCase && (
        <TestCaseDialog
          testCase={expandedTestCase}
          isOpen={true}
          onOpenChange={(open) => !open && setExpandedTestCaseId(null)}
          onTestCaseUpdated={onTestCaseUpdated}
          onNavigatePrev={sortedTestCases.length > 1 ? navigateToPrevious : undefined}
          onNavigateNext={sortedTestCases.length > 1 ? navigateToNext : undefined}
        />
      )}
    </TextContainer>
  );
};

export default LitmusTestCaseTable;
