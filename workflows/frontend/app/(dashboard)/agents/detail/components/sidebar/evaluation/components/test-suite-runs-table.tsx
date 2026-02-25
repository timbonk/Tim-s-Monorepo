import { TestSuiteRun, TestSuiteRunStatus, Agent } from '@/app/(dashboard)/agents/types';
import { EmptyCard } from '@/app/components/cards/emptyCard';
import { TextContainer } from '@/components/containers/TextContainer';
import { Heading5 } from '@/components/typography/brand';
import { DynamicTable } from '@/components/tables/DynamicTable';
import { Loader2, ListChecksIcon, FlaskConical, Filter, PlayCircle, X } from 'lucide-react';
import { selectedAgentAtom } from '@/jotai/agents';
import { useAtomValue } from 'jotai';
import { TicketCell } from '@/app/(dashboard)/tickets/components/tickets-table/components/ticket-cell';
import { useRouter, usePathname, useSearchParams } from 'next/navigation';
import { useState } from 'react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Label } from '@/components/ui/label';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { runRegression, stopTests } from '@/app/(dashboard)/agents/actions';
import { useToast } from '@/hooks/use-toast';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { TableCell } from '@/components/ui/table';

interface TestSuiteRunsTableProps {
  testSuiteRuns: TestSuiteRun[];
  isLoading?: boolean;
  onTestSuiteRunUpdate?: (updatedRun: TestSuiteRun) => void;
  pagination?: {
    currentPage: number;
    totalPages: number;
    rowsPerPage: number;
    onPageChange: (page: number) => void;
    onRowsPerPageChange: (rows: number) => void;
  };
}

// Custom cell component that uses TicketCell for everything except our stop action
const TestSuiteRunsCell = (props: any) => {
  if (props.cellKey === 'cancel_action') {
    return (
      <TableCell className="align-middle text-left pl-4">
        {props.fullData.cancel_action && (
          <div className="flex">
            <button
              onClick={(e) => {
                e.stopPropagation();
                props.onStopTest(props.fullData.originalData.id);
              }}
              disabled={props.stoppingRunId === props.fullData.originalData.id}
              className="inline-flex items-center justify-center px-2 py-1 rounded-md text-xs border bg-red-500/5 text-red-400 border-red-500/20 w-[90px] transition-colors hover:bg-red-500/10 hover:border-red-500/30 disabled:opacity-50 disabled:cursor-not-allowed disabled:hover:bg-red-500/5"
            >
              {props.stoppingRunId === props.fullData.originalData.id ? (
                <>
                  <Loader2 className="h-3 w-3 animate-spin mr-1" />
                  <span className="text-[11px]">Cancelling</span>
                </>
              ) : (
                <>
                  <X className="h-3 w-3 mr-1" />
                  <span>Cancel</span>
                </>
              )}
            </button>
          </div>
        )}
      </TableCell>
    );
  }
  return <TicketCell {...props} />;
};

type TableRow = {
  agent_version: string;
  status: TestSuiteRunStatus;
  pass_rate: number;
  total_simulations: number;
  test_cases: number;
  created_at: string;
  cancel_action: boolean;
  originalData: TestSuiteRun;
};

const TestSuiteRunsTable = ({
  testSuiteRuns,
  isLoading = false,
  onTestSuiteRunUpdate,
  pagination,
}: TestSuiteRunsTableProps) => {
  // Map data for DynamicTable
  const tableData: TableRow[] = testSuiteRuns.map((run) => ({
    agent_version: run.agent_version ? `v${run.agent_version}` : 'DRAFT',
    status: run.status,
    pass_rate: run.pass_rate,
    total_simulations: run.total_simulations,
    test_cases: Array.isArray(run.test_cases) ? run.test_cases.length : (run.test_cases ?? 0),
    created_at: run.created_at,
    cancel_action: run.status === TestSuiteRunStatus.RUNNING,
    originalData: run,
  }));

  const columns = [
    { key: 'agent_version', header: 'Version' },
    { key: 'status', header: 'Status' },
    { key: 'pass_rate', header: 'Pass Rate' },
    { key: 'total_simulations', header: 'Simulations' },
    { key: 'test_cases', header: 'Test Cases' },
    { key: 'created_at', header: 'Run' },
    { key: 'cancel_action', header: '', isHidden: true },
  ];

  const headerMapping = {
    agent_version: 'Version',
    created_at: 'Run',
    pass_rate: 'Pass rate',
    status: 'status',
  };

  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const { toast } = useToast();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const selectedAgent = useAtomValue(selectedAgentAtom) as Agent | null;

  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isRegressionDialogOpen, setIsRegressionDialogOpen] = useState(false);
  const [N, setN] = useState(100);
  const [filtersStr, setFiltersStr] = useState<string>('');
  const [stoppingRunId, setStoppingRunId] = useState<string | null>(null);

  const handleRowClick = (row: TableRow) => {
    const params = new URLSearchParams(searchParams.toString());
    params.set('test_suite_run_id', row.originalData.id);
    router.push(`${pathname}?${params.toString()}`, { scroll: false });
  };

  const handleStopTest = async (testSuiteRunId: string) => {
    if (!accessToken) return;

    setStoppingRunId(testSuiteRunId);
    try {
      const result = await stopTests(accessToken, testSuiteRunId);
      if (result.success) {
        toast({
          title: 'Test suite stopped',
          description: 'The test suite run has been cancelled successfully.',
        });

        // Optimistic update: immediately update the run status to CANCELLED
        if (onTestSuiteRunUpdate) {
          const currentRun = testSuiteRuns.find((run) => run.id === testSuiteRunId);
          if (currentRun) {
            const updatedRun = {
              ...currentRun,
              status: TestSuiteRunStatus.CANCELLED,
            };
            onTestSuiteRunUpdate(updatedRun);
          }
        }
      } else {
        toast({
          title: 'Failed to stop test suite',
          description: result.error || 'An error occurred while stopping the test suite.',
          variant: 'destructive',
        });
      }
    } catch (error) {
      toast({
        title: 'Error stopping test suite',
        description: 'An unexpected error occurred.',
        variant: 'destructive',
      });
    } finally {
      setStoppingRunId(null);
    }
  };

  const handleRunRegression = async () => {
    if (!accessToken || !selectedAgent?.id) return;
    setIsSubmitting(true);
    try {
      let filters: Record<string, any> | undefined = undefined;
      if (filtersStr && filtersStr.trim().length > 0) {
        try {
          const parsed = JSON.parse(filtersStr);
          if (parsed && typeof parsed === 'object') filters = parsed as Record<string, any>;
        } catch (e) {
          toast({
            title: 'Invalid filters JSON',
            description: 'Please provide a valid JSON object for filters.',
          });
          setIsSubmitting(false);
          return;
        }
      }
      const resp = await runRegression(accessToken, {
        agent_id: selectedAgent.id,
        N: Number(N) || 100,
        ...(filters ? { filters } : {}),
      });
      if (resp?.test_suite_run_id) {
        const params = new URLSearchParams(searchParams.toString());
        params.set('test_suite_run_id', resp.test_suite_run_id);
        router.push(`${pathname}?${params.toString()}`, { scroll: false });
        toast({
          title: 'Regression started',
          description: 'Streaming results will appear shortly.',
        });
        setIsRegressionDialogOpen(false);
      } else {
        toast({
          title: 'Unable to start regression',
          description: resp?.error || 'Unknown error',
        });
      }
    } catch (e: any) {
      toast({ title: 'Failed to start regression', description: e?.message || String(e) });
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <>
      <TextContainer variant="heading-5" isForm={true}>
        <Heading5 subheader={'Overview of test suite runs'} isBorder={true}>
          <div className="flex items-center justify-between w-full">
            <span>Test suite runs</span>
            <div className="flex items-center gap-2">
              <Button size="sm" onClick={() => setIsRegressionDialogOpen(true)}>
                Run regression
              </Button>
            </div>
          </div>
        </Heading5>

        {isLoading && (
          <div className="flex justify-center items-center py-12">
            <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
          </div>
        )}

        {!isLoading && testSuiteRuns.length === 0 && <NoSuiteRunsView />}

        {!isLoading && testSuiteRuns.length > 0 && (
          <div className="flex flex-col flex-grow h-[calc(100vh-200px)]">
            <DynamicTable
              className="h-full"
              data={tableData}
              fullData={tableData}
              columns={columns}
              isLoading={isLoading}
              isFetching={false}
              CellComponent={(props: any) => (
                <TestSuiteRunsCell
                  {...props}
                  stoppingRunId={stoppingRunId}
                  onStopTest={handleStopTest}
                />
              )}
              primaryColumns={[
                'status',
                'pass_rate',
                'total_simulations',
                'test_cases',
                'agent_version',
              ]}
              headerMapping={headerMapping}
              onRowClick={handleRowClick}
              pagination={
                pagination
                  ? {
                      ...pagination,
                      entitySingular: 'test suite run',
                      entityPlural: 'test suite runs',
                    }
                  : null
              }
              emptyState={{
                header: 'No test suite runs found',
                description: 'Run some test suites to see data here',
              }}
            />
          </div>
        )}
      </TextContainer>
      <Dialog open={isRegressionDialogOpen} onOpenChange={setIsRegressionDialogOpen}>
        <DialogContent className="sm:max-w-[500px]">
          <DialogHeader>
            <DialogTitle className="text-xl font-semibold">Run Regression Test</DialogTitle>
            <p className="text-sm text-muted-foreground mt-1.5">
              Configure and execute a regression test suite
            </p>
          </DialogHeader>

          <div className="grid gap-5 py-4">
            <div className="space-y-2">
              <Label htmlFor="nCount" className="text-sm font-medium">
                Number of Conversations
              </Label>
              <Input
                id="nCount"
                type="number"
                value={N}
                onChange={(e) => setN(parseInt(e.target.value || '0', 10))}
                placeholder="Enter number (e.g., 100)"
                className="w-full"
              />
              <p className="text-xs text-muted-foreground">
                How many test conversations should be run
              </p>
            </div>

            <div className="space-y-2">
              <Label htmlFor="filters" className="text-sm font-medium">
                Filters <span className="text-muted-foreground font-normal">(Optional)</span>
              </Label>
              <Textarea
                id="filters"
                className="min-h-[100px] font-mono text-sm resize-none"
                placeholder='{"environment": ["prod"], "tag": "customer-service"}'
                value={filtersStr}
                onChange={(e) => setFiltersStr(e.target.value)}
              />
              <p className="text-xs text-muted-foreground">JSON format to filter test scenarios</p>
            </div>
          </div>

          <div className="flex justify-end gap-2 mt-2">
            <Button variant="outline" onClick={() => setIsRegressionDialogOpen(false)}>
              Cancel
            </Button>
            <Button onClick={handleRunRegression} disabled={isSubmitting}>
              {isSubmitting ? (
                <>
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                  Starting...
                </>
              ) : (
                'Run Test'
              )}
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </>
  );
};

export default TestSuiteRunsTable;

const NoSuiteRunsView = () => {
  const selectedAgent = useAtomValue(selectedAgentAtom);

  if (!selectedAgent) return null;

  return (
    <EmptyCard
      icon={ListChecksIcon}
      header="No test suite runs found"
      description={`There are currently no test suite runs available for ${selectedAgent.name}.`}
    />
  );
};
