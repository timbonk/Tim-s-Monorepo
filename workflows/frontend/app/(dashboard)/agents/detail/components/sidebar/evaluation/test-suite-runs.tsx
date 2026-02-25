import TestSuiteRunsTable from './components/test-suite-runs-table';
import { TestSuiteRun, TestSuiteRunStatus } from '@/app/(dashboard)/agents/types';
import { Toaster } from '@/components/ui/toaster';
import { useSearchParams } from 'next/navigation';
import { useEffect, useState } from 'react';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { selectedAgentAtom } from '@/jotai/agents';
import { getTestSuiteRuns, getTestSuiteRunDetail } from '@/app/(dashboard)/agents/actions';
import { toast } from 'sonner';
import LitmusTestTable from './components/litmus-test-results-table';
import { useRouter, usePathname } from 'next/navigation';

const TestSuiteRuns = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);

  const searchParams = useSearchParams();

  // Selected agent provides template + version ids.
  const selectedAgent = useAtomValue(selectedAgentAtom);

  const agentTemplateId = selectedAgent?.agent_template?.id ?? null;

  const [suiteRuns, setSuiteRuns] = useState<TestSuiteRun[]>([]);
  const [total, setTotal] = useState<number>(0);
  const [limit, setLimit] = useState<number>(15);
  const [page, setPage] = useState<number>(1);
  const [detailedRun, setDetailedRun] = useState<TestSuiteRun | null>(null);
  const [isDetailLoading, setIsDetailLoading] = useState(false);
  const [isLoading, setIsLoading] = useState(false);

  const fetchSuiteRuns = async (token: string, templateId: string) => {
    setIsLoading(true);
    try {
      const offset = (page - 1) * limit;
      const resp = await getTestSuiteRuns({
        accessToken: token,
        agentTemplateId: templateId,
        limit: limit,
        offset: offset,
      });
      if (Array.isArray(resp)) {
        setSuiteRuns(resp);
        setTotal(resp.length);
      } else {
        setSuiteRuns(resp.items || []);
        setTotal(resp.total || 0);
      }
    } catch (error) {
      console.error('Error fetching test suite runs:', error);
      toast.error('Unable to fetch test suite runs');
      setSuiteRuns([]);
      setTotal(0);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    if (!accessToken || !agentTemplateId) return;
    fetchSuiteRuns(accessToken, agentTemplateId);
  }, [accessToken, agentTemplateId, page, limit]);

  const suiteRunId = searchParams.get('test_suite_run_id');
  const router = useRouter();
  const pathname = usePathname();

  const activeSuiteRun = detailedRun || suiteRuns.find((run) => run.id === suiteRunId);

  // Fetch detail when suiteRunId changes
  useEffect(() => {
    // Clear any existing detail to avoid showing stale data while the new data loads
    setDetailedRun(null);

    if (!suiteRunId || !accessToken) {
      return;
    }

    // Check if we already have detailed results cached in suiteRuns
    const existing = suiteRuns.find((run) => run.id === suiteRunId && run.test_results);
    if (existing && existing.test_results) {
      setDetailedRun(existing);
      return;
    }

    let mounted = true;
    let timer: any = null;
    const poll = async () => {
      if (!mounted) return;
      setIsDetailLoading(true);
      try {
        const detail = await getTestSuiteRunDetail(accessToken as string, suiteRunId as string);
        if (!mounted) return;
        setDetailedRun(detail);
        setSuiteRuns((prev) => prev?.map((r) => (r.id === detail.id ? detail : r)));
        // Continue polling while running
        const stillRunning =
          detail.status === TestSuiteRunStatus.NOT_STARTED ||
          detail.status === TestSuiteRunStatus.RUNNING;
        if (stillRunning) {
          timer = setTimeout(poll, 10000); // poll every 10s while running
        }
      } catch (error) {
        console.error('Error fetching test suite run detail:', error);
        toast.error('Unable to fetch test suite run detail');
      } finally {
        setIsDetailLoading(false);
      }
    };

    poll();
    return () => {
      mounted = false;
      if (timer) clearTimeout(timer);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [suiteRunId, accessToken]);

  const handleBackToSuiteRuns = () => {
    const params = new URLSearchParams(searchParams.toString());
    params.delete('test_suite_run_id');
    router.push(`${pathname}?${params.toString()}`, { scroll: false });
    // Reset detail state to force fresh fetch on selection change
    setDetailedRun(null);
  };

  const handleTestSuiteRunUpdate = (updatedRun: TestSuiteRun) => {
    setSuiteRuns((prev) => prev.map((run) => (run.id === updatedRun.id ? updatedRun : run)));
    // Also update detailed run if it's the same one
    if (detailedRun?.id === updatedRun.id) {
      setDetailedRun(updatedRun);
    }
  };

  return (
    <div className="w-full">
      {activeSuiteRun ? (
        <LitmusTestTable
          testResults={activeSuiteRun?.test_results ?? []}
          isLoading={isDetailLoading}
          onBack={handleBackToSuiteRuns}
          runId={activeSuiteRun?.id || undefined}
        />
      ) : (
        <TestSuiteRunsTable
          testSuiteRuns={suiteRuns}
          isLoading={isLoading}
          onTestSuiteRunUpdate={handleTestSuiteRunUpdate}
          pagination={{
            currentPage: page,
            totalPages: Math.max(1, Math.ceil(total / limit)),
            rowsPerPage: limit,
            onPageChange: (p: number) => setPage(p),
            onRowsPerPageChange: (rows: number) => {
              setPage(1);
              setLimit(rows);
            },
          }}
        />
      )}
      <Toaster />
    </div>
  );
};

export default TestSuiteRuns;
