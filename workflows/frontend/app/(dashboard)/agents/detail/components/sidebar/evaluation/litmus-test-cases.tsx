import { TestCase } from '@/app/(dashboard)/agents/types';
import { Toaster } from '@/components/ui/toaster';
import { useSearchParams } from 'next/navigation';
import { useEffect, useRef, useState } from 'react';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { getLitmusTestCases } from '@/app/(dashboard)/agents/actions';
import LitmusTestCaseTable from './components/litmus-test-case-table';
import { toast } from 'sonner';
import { useQuery, useQueryClient } from '@tanstack/react-query';

const QUERY_KEYS = {
  LITMUS_TEST_CASES: 'litmus.test_cases',
} as const;

type LitmusTestCasesResponse = {
  items: TestCase[];
  total: number;
  limit?: number;
  offset?: number;
};

const LitmusTestCases = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const queryClient = useQueryClient();

  const searchParams = useSearchParams();
  const agentId = searchParams.get('agentId');

  const [limit, setLimit] = useState<number>(15);
  const [page, setPage] = useState<number>(1);

  const { data, isLoading, isError, error } = useQuery<LitmusTestCasesResponse>({
    queryKey: [QUERY_KEYS.LITMUS_TEST_CASES, accessToken, agentId, page, limit],
    queryFn: async () => {
      if (!accessToken || !agentId) {
        throw new Error('Missing context to fetch test cases');
      }
      const offset = (page - 1) * limit;
      return getLitmusTestCases({
        accessToken: accessToken,
        agentId: agentId,
        limit: limit,
        offset: offset,
      });
    },
    enabled: !!accessToken && !!agentId,
    // Only keep previous data when paginating within the same org/agent.
    // When switching orgs or agents, show loading state instead of stale data.
    placeholderData: (previousData, previousQuery) => {
      const previousAccessToken = previousQuery?.queryKey?.[1];
      const previousAgentId = previousQuery?.queryKey?.[2];
      const sameContext = previousAccessToken === accessToken && previousAgentId === agentId;
      return sameContext ? previousData : undefined;
    },
  });

  // Handle page adjustment when data changes (e.g., after deletion)
  useEffect(() => {
    if (!data) return;

    const nextTotal = data.total || 0;
    const computedTotalPages = limit > 0 ? Math.ceil(nextTotal / limit) : 1;

    // If the current page is now out of range (e.g., deleted last page),
    // reset to the last available page.
    if (computedTotalPages === 0) {
      if (page !== 1) {
        setPage(1);
      }
    } else if (page > computedTotalPages) {
      setPage(computedTotalPages);
    }
  }, [data, limit, page]);

  // Handle errors (use ref to prevent duplicate toasts on re-renders)
  const errorShownRef = useRef(false);
  useEffect(() => {
    if (isError && !errorShownRef.current) {
      errorShownRef.current = true;
      console.error('Error fetching test cases:', error);
      toast.error('Unable to fetch test cases');
    }
    if (!isError) {
      errorShownRef.current = false;
    }
  }, [isError, error]);

  // Clear stale data on error to prevent actions on outdated test cases
  const testCases = isError ? [] : data?.items || [];
  const total = isError ? 0 : data?.total || 0;

  // Function to refresh test cases (after deletion or update)
  const invalidateTestCases = () => {
    if (!accessToken || !agentId) return;
    queryClient.invalidateQueries({
      queryKey: [QUERY_KEYS.LITMUS_TEST_CASES, accessToken, agentId],
      exact: false,
    });
  };

  return (
    <div className="w-full">
      <LitmusTestCaseTable
        testCases={testCases}
        isLoading={isLoading}
        onTestCaseDeleted={invalidateTestCases}
        onTestCaseUpdated={invalidateTestCases}
        pagination={{
          currentPage: page,
          totalPages: Math.max(1, Math.ceil(total / limit)),
          rowsPerPage: limit,
          onPageChange: (p) => setPage(p),
          onRowsPerPageChange: (rows) => {
            setPage(1);
            setLimit(rows);
          },
        }}
      />
      <Toaster />
    </div>
  );
};

export default LitmusTestCases;
