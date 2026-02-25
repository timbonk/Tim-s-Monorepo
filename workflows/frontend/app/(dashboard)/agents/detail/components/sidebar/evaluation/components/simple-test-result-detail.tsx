import { TestResult, TestResultStatus, SimulationResult } from '@/app/(dashboard)/agents/types';
import { Button } from '@/components/ui/button';
import { ChevronLeft, Trash2, ChevronDown, ChevronUp, MessageSquare } from 'lucide-react';
import { useState } from 'react';
import { deleteTestResults } from '@/app/(dashboard)/agents/actions';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { toast } from '@/hooks/use-toast';
import { Badge } from '@/components/ui/badge';
import { OpenAIMessageList } from '@/components/ui/chat/open-ai-message-list';
import { FailedSimulationCard } from './failed-simulation-card';
import { FormattedReasoning } from './formatted-reasoning';

const SimpleTestResultDetail = ({
  testResult,
  setTestResult,
}: {
  testResult: TestResult;
  setTestResult: (result: TestResult | null) => void;
}) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const [isDeleting, setIsDeleting] = useState(false);
  const [selectedSimulation, setSelectedSimulation] = useState<number | null>(null);
  const [showAllSimulations, setShowAllSimulations] = useState(false);

  async function handleDelete() {
    if (!accessToken) return;
    setIsDeleting(true);
    try {
      await deleteTestResults(accessToken, testResult.id);
      toast({ title: 'Deleted', description: 'Test result deleted' });
      setTestResult(null);
    } catch (e) {
      toast({
        title: 'Error',
        description: 'Failed to delete test result',
        variant: 'destructive',
      });
    } finally {
      setIsDeleting(false);
    }
  }

  // Calculate overall status and statistics
  const simulationResults = testResult.simulation_results || [];
  const passedCount = simulationResults.filter(
    (sim) => sim.status === TestResultStatus.PASSED,
  ).length;
  const failedCount = simulationResults.filter(
    (sim) => sim.status === TestResultStatus.FAILED,
  ).length;
  const deviatedCount = simulationResults.filter(
    (sim) => sim.status === TestResultStatus.DEVIATED,
  ).length;
  const totalCount = simulationResults.length;
  const passRate = totalCount > 0 ? Math.round((passedCount / totalCount) * 100) : 0;

  // Overall status: all passed = passed, any failed = failed, otherwise deviated
  const overallStatus =
    passedCount === totalCount
      ? TestResultStatus.PASSED
      : failedCount > 0
        ? TestResultStatus.FAILED
        : TestResultStatus.DEVIATED;

  return (
    <div className="w-full min-h-screen text-primary space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <Button variant="outline" size="sm" onClick={() => setTestResult(null)} className="gap-2">
          <ChevronLeft className="h-4 w-4" /> Back to tests
        </Button>

        <Button
          variant="outline"
          size="sm"
          onClick={handleDelete}
          disabled={isDeleting}
          className="text-red-500 border-red-500 hover:bg-red-950/20 gap-1"
        >
          <Trash2 className="h-4 w-4" /> {isDeleting ? 'Deleting...' : 'Delete'}
        </Button>
      </div>

      {/* Test Case Info */}
      <div className="rounded-lg border border-border/60 bg-background-secondary p-6 space-y-3">
        <div className="flex items-center gap-3 flex-wrap">
          <h2 className="text-lg font-semibold">{testResult.test_case.name}</h2>
          <StatusBadge status={overallStatus} />
          <Badge variant="outline" className="text-xs">
            {passRate}% Pass Rate ({passedCount}/{totalCount})
          </Badge>
        </div>
        <p className="text-sm text-muted-foreground">{testResult.test_case.description}</p>
        <p className="text-xs text-muted-foreground">
          Run at: {new Date(testResult.created_at).toLocaleString()}
        </p>

        {/* Agent Version and ID */}
        <div className="flex items-center gap-4 text-xs text-muted-foreground">
          {testResult.agent_version && (
            <span>
              Agent Version:{' '}
              <span className="font-medium text-foreground">v{testResult.agent_version}</span>
            </span>
          )}
          {testResult.agent_id && (
            <span>
              Agent ID:{' '}
              <span className="font-mono text-foreground">
                {testResult.agent_id.slice(0, 8)}...
              </span>
            </span>
          )}
        </div>

        {/* Simulation Statistics */}
        <div className="flex items-center gap-4 text-xs">
          <span className="text-green-400">{passedCount} Passed</span>
          <span className="text-red-400">{failedCount} Failed</span>
          <span className="text-yellow-400">{deviatedCount} Deviated</span>
        </div>
      </div>

      {/* Simulation Results */}
      <div className="rounded-lg border border-border bg-background-secondary/60 p-6 space-y-6">
        <div className="flex items-center justify-between">
          <h3 className="text-md font-medium">Simulation Results ({totalCount})</h3>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => setShowAllSimulations(!showAllSimulations)}
            className="gap-1 text-sm"
          >
            {showAllSimulations ? (
              <ChevronUp className="h-4 w-4" />
            ) : (
              <ChevronDown className="h-4 w-4" />
            )}
            {showAllSimulations ? 'Hide All' : 'Show All'}
          </Button>
        </div>

        {/* Individual Simulation Controls */}
        <div className="space-y-3">
          <h4 className="text-sm font-medium text-muted-foreground">Select Simulation</h4>
          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-5 gap-3">
            {simulationResults.map((simulation, index) => {
              const isSelected = selectedSimulation === index;
              return (
                <div
                  key={index}
                  onClick={() => setSelectedSimulation(isSelected ? null : index)}
                  className={`
                                        relative cursor-pointer rounded-lg border p-3 transition-all duration-200 hover:shadow-md
                                        ${
                                          isSelected
                                            ? 'border-blue-500 bg-blue-950/20 ring-1 ring-blue-500/50'
                                            : 'border-border bg-background-secondary/50 hover:border-border'
                                        }
                                    `}
                >
                  <div className="text-center space-y-2">
                    <div className="text-sm font-medium">Sim {index + 1}</div>
                    <StatusBadge status={simulation.status} size="default" />
                    {isSelected && (
                      <div className="absolute -top-1 -right-1">
                        <div className="w-3 h-3 bg-blue-500 rounded-full ring-2 ring-background-secondary"></div>
                      </div>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Selected Simulation Detail */}
        {selectedSimulation !== null && (
          <div className="border-t border-border pt-6">
            <SimulationDetail
              simulation={simulationResults[selectedSimulation]}
              index={selectedSimulation}
            />
          </div>
        )}

        {/* All Simulations View */}
        {showAllSimulations && (
          <div className="border-t border-border pt-6 space-y-4">
            <h4 className="text-sm font-medium text-muted-foreground">All Simulations</h4>
            {simulationResults.map((simulation, index) => (
              <SimulationDetail
                key={index}
                simulation={simulation}
                index={index}
                collapsed={true}
              />
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

export default SimpleTestResultDetail;

const SimulationDetail = ({
  simulation,
  index,
  collapsed = false,
}: {
  simulation: SimulationResult;
  index: number;
  collapsed?: boolean;
}) => {
  const [isExpanded, setIsExpanded] = useState(!collapsed);

  return (
    <div className="rounded-lg border border-border/50 bg-background-secondary/50 overflow-hidden">
      <div className="p-4">
        <div className="flex items-center justify-between mb-3">
          <div className="flex items-center gap-3">
            <div className="flex items-center gap-2">
              <div className="w-8 h-8 rounded-full bg-blue-500/20 border border-blue-500/30 flex items-center justify-center">
                <span className="text-sm font-medium text-blue-400">{index + 1}</span>
              </div>
              <h4 className="font-medium text-lg">Simulation {index + 1}</h4>
            </div>
            <StatusBadge status={simulation.status} />
          </div>
          {collapsed && (
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setIsExpanded(!isExpanded)}
              className="gap-2 text-muted-foreground hover:text-foreground"
            >
              {isExpanded ? (
                <>
                  <ChevronUp className="h-4 w-4" />
                  Collapse
                </>
              ) : (
                <>
                  <ChevronDown className="h-4 w-4" />
                  Expand
                </>
              )}
            </Button>
          )}
        </div>

        {simulation.status_reasoning && (
          <div className="mb-4 p-3 rounded-md bg-background-secondary/50 border border-border/30">
            <div className="flex items-start gap-2">
              <div className="mt-0.5">
                <div className="w-2 h-2 rounded-full bg-blue-400"></div>
              </div>
              <div>
                <p className="text-xs font-medium text-muted-foreground mb-1">
                  {simulation.status === TestResultStatus.FAILED ? 'Failure Reason' : 'Reasoning'}
                </p>
                <FormattedReasoning text={simulation.status_reasoning} />
              </div>
            </div>
          </div>
        )}
      </div>

      {isExpanded && (
        <div className="border-t border-border/30 bg-background-secondary/30">
          <div className="p-4">
            {/* Special card for failed simulations with no conversation */}
            {simulation.status === TestResultStatus.FAILED &&
            (!simulation.generated_conversation ||
              simulation.generated_conversation.length === 0) ? (
              <FailedSimulationCard />
            ) : (
              <>
                <div className="flex items-center gap-2 mb-3">
                  <MessageSquare className="h-4 w-4 text-muted-foreground" />
                  <h5 className="text-sm font-medium text-muted-foreground">
                    Generated Conversation
                  </h5>
                </div>
                <div className="rounded-md border border-border/20 bg-background-secondary/50 p-4 max-h-96 overflow-y-auto">
                  <OpenAIMessageList
                    messages={simulation.generated_conversation as any[]}
                    showTimestamps={false}
                    showToolCalls={true}
                  />
                </div>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
};

const StatusBadge = ({
  status,
  size = 'default',
}: {
  status: TestResultStatus;
  size?: 'default' | 'xs';
}) => {
  let colorClasses = 'bg-background-secondary text-muted-foreground border-border';
  let label: string = status;
  let sizeClasses = size === 'xs' ? 'text-xs px-1 py-0 h-4' : '';

  switch (status) {
    case TestResultStatus.PASSED:
      colorClasses = 'bg-green-950/20 text-green-400 border-green-900';
      label = 'Passed';
      break;
    case TestResultStatus.FAILED:
      colorClasses = 'bg-red-950/20 text-red-400 border-red-900';
      label = 'Failed';
      break;
    case TestResultStatus.DEVIATED:
      colorClasses = 'bg-yellow-950/20 text-yellow-400 border-yellow-900';
      label = 'Deviated';
      break;
  }

  return <Badge className={`${colorClasses} ${sizeClasses}`}>{label}</Badge>;
};
