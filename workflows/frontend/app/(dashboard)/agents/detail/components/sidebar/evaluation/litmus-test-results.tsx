import LitmusTestTable from './components/litmus-test-results-table';
import { TestResult } from '@/app/(dashboard)/agents/types';
import { Toaster } from '@/components/ui/toaster';
import { useSearchParams } from 'next/navigation';
import { useEffect, useState } from 'react';
import SimpleTestResultDetail from './components/simple-test-result-detail';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { getLitmusTestResults } from '@/app/(dashboard)/agents/actions';
import { toast } from '@/hooks/use-toast';

const LitmusTestResults = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);

  const searchParams = useSearchParams();
  const testResultId = searchParams.get('test_result_id');
  const agentIdParam = searchParams.get('agentId');

  // Create a properly typed state variable for the agent ID
  const [agentId, setAgentId] = useState<string | null>(null);
  const [testResults, setTestResults] = useState<TestResult[]>([]);
  const [isLoading, setIsLoading] = useState(false);

  const activeTestResult: TestResult | undefined = testResults.find(
    (test) => test.id === testResultId,
  );
  const [testResult, setTestResult] = useState<TestResult | undefined>(activeTestResult);

  // Wrapper function to handle the type mismatch
  const handleSetTestResult = (result: TestResult | null) => {
    setTestResult(result as TestResult | undefined);
  };

  // Update agentId when the URL parameter changes
  useEffect(() => {
    setAgentId(agentIdParam);
  }, [agentIdParam]);

  // Function to fetch test results
  const fetchTestResults = async (token: string, id: string) => {
    setIsLoading(true);
    try {
      const results = await getLitmusTestResults(token, id);
      setTestResults(results);
    } catch (error) {
      console.error('Error fetching test results:', error);
      toast({
        title: 'Error fetching test results',
        description: 'Please try again later.',
        variant: 'destructive',
      });
      setTestResults([]);
    } finally {
      setIsLoading(false);
    }
  };

  // Function to refresh test results after deletion
  const refreshTestResults = () => {
    if (!accessToken || !agentId) return;
    fetchTestResults(accessToken, agentId);
  };

  // Fetch test results on page load
  useEffect(() => {
    // Early return if we don't have the required data
    if (!accessToken || !agentId) return;

    if (accessToken && agentId) {
      fetchTestResults(accessToken, agentId);
    }
  }, [accessToken, agentId]);

  return (
    <>
      {testResult && (
        <SimpleTestResultDetail testResult={testResult} setTestResult={handleSetTestResult} />
      )}
      {!testResult && (
        <LitmusTestTable
          testResults={testResults}
          isLoading={isLoading}
          onResultsDeleted={refreshTestResults}
        />
      )}
      <Toaster />
    </>
  );
};

export default LitmusTestResults;
