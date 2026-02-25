'use client';

import { deleteTestResults } from '@/app/(dashboard)/agents/actions';
import { TestResult, TestResultStatus } from '@/app/(dashboard)/agents/types';
import { EmptyCard } from '@/app/components/cards/emptyCard';
import { TextContainer } from '@/components/containers/TextContainer';
import { Heading5 } from '@/components/typography/brand';
import { DynamicTable } from '@/components/tables/DynamicTable';
import { toast } from 'sonner';
import { Button } from '@/components/ui/button';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { selectedAgentAtom } from '@/jotai/agents';
import { useAtomValue } from 'jotai';
import { Loader2, TestTubeIcon } from 'lucide-react';
import { useState } from 'react';
import DeleteTestResultDialog from './delete-test-result-dialog';
import { TicketCell } from '@/app/(dashboard)/tickets/components/tickets-table/components/ticket-cell';
import TestResultDialog from './test-result-dialog';
import TestSuiteMetrics from './test-suite-metrics';
import { useMemo, useEffect } from 'react';

// Helper function to calculate overall status from simulation results
const calculateOverallStatus = (
  testResult: TestResult,
): {
  status: TestResultStatus;
  pass_rate: number;
  total_simulations: number;
} => {
  const simulationResults = testResult.simulation_results || [];
  const passedCount = simulationResults.filter(
    (sim) => sim.status === TestResultStatus.PASSED,
  ).length;
  const failedCount = simulationResults.filter(
    (sim) => sim.status === TestResultStatus.FAILED,
  ).length;
  const cancelledCount = simulationResults.filter(
    (sim) => sim.status === TestResultStatus.CANCELLED,
  ).length;
  const totalCount = simulationResults.length;
  const pass_rate = totalCount > 0 ? Math.round((passedCount / totalCount) * 100) : 0;

  // Overall status: all passed = passed, any failed = failed, otherwise deviated
  const overallStatus =
    passedCount === totalCount
      ? TestResultStatus.PASSED
      : failedCount > 0
        ? TestResultStatus.FAILED
        : cancelledCount > 0
          ? TestResultStatus.CANCELLED
          : TestResultStatus.DEVIATED;

  return { status: overallStatus, pass_rate, total_simulations: totalCount };
};

// Grouping logic removed; we now render a simple, sorted list of results

interface LitmusTestTableProps {
  testResults: TestResult[];
  isLoading?: boolean;
  onResultsDeleted?: () => void;
  onBack?: () => void;
  runId?: string;
}

type TableRow = {
  name: string;
  status: TestResultStatus;
  pass_rate: number;
  total_simulations: number;
  created_at: string;
  originalData: TestResult;
  actions?: {
    onDelete: (e: React.MouseEvent) => void;
    deleteText: string;
  };
};

const LitmusTestTable = ({
  testResults,
  isLoading = false,
  onResultsDeleted,
  onBack,
  runId,
}: LitmusTestTableProps) => {
  const [activeTestId, setActiveTestId] = useState<string | null>(null);
  const [testResultToDelete, setTestResultToDelete] = useState<TestResult | null>(null);
  const [isDeleteDialogOpen, setIsDeleteDialogOpen] = useState(false);
  const accessToken = useAtomValue(activeOrgTokenAtom);

  // Sort by creation time (newest first) – used for navigation and table rows
  const sortedTests = [...testResults].sort(
    (a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime(),
  );

  // Compute current index from ID to handle data refreshes
  const activeIndex = activeTestId ? sortedTests.findIndex((t) => t.id === activeTestId) : null;
  const isValidIndex = activeIndex !== null && activeIndex >= 0;

  function handleTestClick(testCaseId: string) {
    setActiveTestId(testCaseId);
  }

  const hasPreviousResult = isValidIndex && activeIndex > 0;
  const hasNextResult = isValidIndex && activeIndex < sortedTests.length - 1;
  const navigateToPrevious = () => {
    if (!hasPreviousResult || !isValidIndex) return;
    const nextIdx = activeIndex - 1;
    if (nextIdx >= 0) {
      setActiveTestId(sortedTests[nextIdx].id);
    }
  };
  const navigateToNext = () => {
    if (!hasNextResult || !isValidIndex) return;
    const nextIdx = activeIndex + 1;
    if (nextIdx < sortedTests.length) {
      setActiveTestId(sortedTests[nextIdx].id);
    }
  };

  // Get active test result with validation to handle data refresh edge cases
  const activeTestResult = useMemo(() => {
    if (!activeTestId || !isValidIndex) return null;

    // Double-check the ID matches to handle data refresh edge cases
    const testAtIndex = sortedTests[activeIndex as number];
    if (testAtIndex?.id !== activeTestId) {
      // Fallback: find by ID if index is stale
      return sortedTests.find((t) => t.id === activeTestId) || null;
    }

    return testAtIndex;
  }, [activeTestId, sortedTests, activeIndex, isValidIndex]);

  // Reset state when data changes significantly
  useEffect(() => {
    if (activeTestId && !sortedTests.find((t) => t.id === activeTestId)) {
      // Active test no longer exists, clear selection
      setActiveTestId(null);
    }
  }, [sortedTests, activeTestId]);

  async function handleDeleteTestResult() {
    if (!testResultToDelete || !accessToken) return;

    try {
      await deleteTestResults(accessToken, testResultToDelete.id);
      toast.success('The test result has been successfully deleted.');
      if (onResultsDeleted) {
        onResultsDeleted();
      }
    } catch (error) {
      toast.error('Failed to delete test result.');
    }

    setTestResultToDelete(null);
    setIsDeleteDialogOpen(false);
  }

  const tableData: TableRow[] = sortedTests.map((test) => {
    const { status, pass_rate, total_simulations } = calculateOverallStatus(test);
    return {
      name: test.test_case.name,
      status,
      pass_rate,
      total_simulations,
      created_at: test.created_at,
      originalData: test,
      actions: {
        onDelete: (e: React.MouseEvent) => {
          e.stopPropagation();
          setTestResultToDelete(test);
          setIsDeleteDialogOpen(true);
        },
        deleteText: 'Delete',
      },
    };
  });

  // Define columns for the DynamicTable
  const columns = [
    { key: 'name', header: 'Test Case', width: '250px' },
    { key: 'status', header: 'Status' },
    { key: 'pass_rate', header: 'Pass Rate' },
    { key: 'total_simulations', header: 'Simulations' },
    { key: 'created_at', header: 'Run' },
    { key: 'actions', isHidden: true },
  ];

  const headerMapping = {
    created_at: 'Run',
    pass_rate: 'Pass rate',
    status: 'status',
  };

  return (
    <TextContainer variant="heading-5" isForm={true}>
      <Heading5 subheader={'View and analyze test results'} isBorder={true}>
        <div className="flex items-center gap-2 w-full">
          {onBack && (
            <button
              onClick={onBack}
              className="w-8 h-8 rounded border border-border flex items-center justify-center hover:bg-background-secondary transition-colors"
            >
              <span className="text-sm">←</span>
            </button>
          )}
          Test results
        </div>
      </Heading5>

      {activeTestResult ? (
        <TestResultDialog
          testResult={activeTestResult}
          isOpen={!!activeTestResult}
          onOpenChange={(open: boolean) => !open && setActiveTestId(null)}
          onNavigatePrev={sortedTests.length > 1 ? navigateToPrevious : undefined}
          onNavigateNext={sortedTests.length > 1 ? navigateToNext : undefined}
        />
      ) : (
        <>
          {isLoading && (
            <div className="flex justify-center items-center py-12">
              <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
            </div>
          )}

          {!isLoading && testResults.length === 0 && <NoTestResultsView />}

          {!isLoading && testResults.length > 0 && (
            <>
              <TestSuiteMetrics testResults={testResults} />
              <div className="flex flex-col flex-grow h-[calc(100vh-300px)]">
                <DynamicTable
                  className="h-full"
                  data={tableData}
                  columns={columns}
                  isLoading={isLoading}
                  isFetching={false}
                  CellComponent={TicketCell}
                  primaryColumns={['status', 'pass_rate', 'total_simulations']}
                  onRowClick={(row) => {
                    if (row.status !== TestResultStatus.CANCELLED) {
                      handleTestClick(row.originalData.id);
                    }
                  }}
                  headerMapping={headerMapping}
                  emptyState={{
                    header: 'No test results found',
                    description: 'Run some tests to see results here',
                  }}
                />
              </div>
            </>
          )}
        </>
      )}

      <DeleteTestResultDialog
        isOpen={isDeleteDialogOpen}
        onOpenChange={setIsDeleteDialogOpen}
        onConfirm={handleDeleteTestResult}
        testDescription={testResultToDelete?.test_case.name}
      />
    </TextContainer>
  );
};

export default LitmusTestTable;

const NoTestResultsView = () => {
  const selectedAgent = useAtomValue(selectedAgentAtom);

  if (!selectedAgent) return;

  return (
    <EmptyCard
      icon={TestTubeIcon}
      header="No test results found"
      description={`There are currently no test results available for ${selectedAgent.name}.`}
    />
  );
};
