import { useEffect, useState } from 'react';
import { Dialog, DialogContent } from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import {
  X,
  ChevronDown,
  ChevronUp,
  CheckCircle2,
  Loader2,
  Hash,
  Clock,
  BookOpen,
  AlertCircle,
  XCircle,
  FlaskConical,
  Settings2,
} from 'lucide-react';
import { toast } from 'sonner';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { TestCase, CreateTestCase } from '../../../types';
import { createTestCase } from '../../../actions';
import ObjectFormatter from '@/components/configs/objectFormatter';

/**
 * Default values for test case assignments from LLM generation.
 * These get mapped to proper assignments when saving.
 */
interface AssignmentDefaults {
  variable_store_overrides?: Record<string, unknown>;
  initialization_values?: Record<string, unknown>;
  real_tool_allow_list?: string[];
  run_initialization_code?: boolean;
}

/**
 * Test case from LLM generation - has assignment_defaults instead of assignments.
 * We omit 'assignments' since these are populated only when saving.
 */
interface GeneratedTestCase extends Omit<TestCase, 'assignments'> {
  assignment_defaults?: AssignmentDefaults;
  // Generated test cases may not have assignments yet (only after saving)
  assignments?: TestCase['assignments'];
}

interface VariableStoreOverridesSectionProps {
  testCase: GeneratedTestCase;
  agentTemplateId?: string;
}

/** Small component to render variable store overrides for a matching assignment. */
const VariableStoreOverridesSection = ({
  testCase,
  agentTemplateId,
}: VariableStoreOverridesSectionProps) => {
  // Check assignments first (saved test cases), fallback to assignment_defaults (generated test cases)
  const assignment = testCase.assignments?.find((a) => a.agent_template_id === agentTemplateId);
  const overrides =
    assignment?.variable_store_overrides ?? testCase.assignment_defaults?.variable_store_overrides;

  if (!overrides || Object.keys(overrides).length === 0) return null;

  return (
    <div className="bg-background-secondary rounded-lg p-4 border border-border/60 transition-all duration-300 hover:border-amber-500/20 hover:shadow-[0_0_10px_rgba(245,158,11,0.1)]">
      <div className="flex items-center mb-3 text-amber-500">
        <div className="p-1.5 bg-amber-500/10 rounded-md mr-2">
          <Settings2 className="w-4 h-4" />
        </div>
        <h4 className="font-medium">Variable Store Overrides</h4>
      </div>
      <div className="text-secondary text-sm leading-relaxed">
        <ObjectFormatter config={overrides} />
      </div>
    </div>
  );
};

interface GeneratedTestCasesDialogProps {
  testCases: GeneratedTestCase[];
  agentTemplateId?: string;
  isOpen: boolean;
  onClose: () => void;
  onSaved?: () => void;
}

export const GeneratedTestCasesDialog = ({
  testCases,
  agentTemplateId,
  isOpen,
  onClose,
  onSaved,
}: GeneratedTestCasesDialogProps) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const [isSavingBulk, setIsSavingBulk] = useState(false);
  const [savingIds, setSavingIds] = useState<Record<string, boolean>>({});
  const [createdIds, setCreatedIds] = useState<Record<string, boolean>>({});
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [visibleTestCases, setVisibleTestCases] = useState<string[]>([]);
  const [modalVisible, setModalVisible] = useState(false);
  const [scheduledTestCases, setScheduledTestCases] = useState<Set<string>>(new Set());

  useEffect(() => {
    const timeoutIds: NodeJS.Timeout[] = [];

    if (isOpen) {
      // Reset on initial open
      if (!modalVisible) {
        setVisibleTestCases([]);
        setModalVisible(true);
        setScheduledTestCases(new Set());
      }

      // Get test cases that haven't been scheduled yet
      const unscheduledTestCases = testCases.filter((tc) => !scheduledTestCases.has(tc.id));

      if (unscheduledTestCases.length > 0) {
        // Calculate the starting index based on already scheduled test cases
        const startIndex = scheduledTestCases.size;

        // Mark these test cases as scheduled
        setScheduledTestCases((prev) => {
          const newSet = new Set(prev);
          unscheduledTestCases.forEach((tc) => newSet.add(tc.id));
          return newSet;
        });

        // Schedule animations for unscheduled test cases
        unscheduledTestCases.forEach((tc, idx) => {
          const timeoutId = setTimeout(
            () => {
              setVisibleTestCases((prev) => {
                if (prev.includes(tc.id)) return prev;
                return [...prev, tc.id];
              });
            },
            (startIndex + idx) * 100,
          );
          timeoutIds.push(timeoutId);
        });
      }
    } else {
      // Reset everything when dialog closes
      setModalVisible(false);
      setVisibleTestCases([]);
      setExpandedId(null);
      setScheduledTestCases(new Set());
    }

    return () => {
      timeoutIds.forEach((id) => clearTimeout(id));
    };
  }, [isOpen, testCases]);

  const toggleExpand = (id: string) => {
    setExpandedId(expandedId === id ? null : id);
  };

  const handleSaveBulk = async () => {
    if (!accessToken) {
      toast.error('Missing auth token');
      return;
    }
    if (!agentTemplateId) {
      toast.error('Missing agent template ID');
      return;
    }

    setIsSavingBulk(true);
    try {
      const results = await Promise.all(
        testCases.map((tc) => {
          // Extract assignment_defaults (from LLM generation) and map to proper assignments array
          const { assignment_defaults, ...testCaseData } = tc;
          const testCasePayload: Partial<CreateTestCase> = {
            ...testCaseData,
            assignments: [{ agent_template_id: agentTemplateId, ...assignment_defaults }],
          };
          return createTestCase(accessToken, agentTemplateId, testCasePayload);
        }),
      );

      const failed = results.filter((r) => !r.success);
      if (failed.length === 0) {
        toast.success(`Saved ${results.length} test case${results.length === 1 ? '' : 's'}`);
        onSaved?.();
        onClose();
      } else {
        toast.error(`Failed to save ${failed.length} test case${failed.length === 1 ? '' : 's'}`);
      }
    } catch (err) {
      console.error('Error saving test cases', err);
      toast.error(err instanceof Error ? err.message : 'Error saving test cases');
    } finally {
      setIsSavingBulk(false);
    }
  };

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent
        className={`max-w-4xl max-h-[90vh] p-0 border border-border rounded-xl overflow-hidden bg-background-secondary shadow-2xl transition-transform duration-300 ease-out origin-center ${
          modalVisible ? 'scale-100' : 'scale-95'
        }`}
      >
        {/* Header */}
        <div className="sticky top-0 z-10 flex items-center p-6 border-b border-border/70 bg-background-color/95 backdrop-blur-sm">
          <div className="mr-4 bg-blue-500/10 p-2 rounded-lg">
            <FlaskConical className="w-6 h-6 text-blue-500" />
          </div>
          <div className="flex-1">
            <h2 className="text-xl font-bold text-primary">Generated Test Cases</h2>
            <p className="text-secondary">
              {testCases.length} test case{testCases.length === 1 ? '' : 's'} ready for execution
            </p>
          </div>
          <button
            onClick={onClose}
            className="text-secondary hover:text-primary hover:bg-hover p-2 rounded-full transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Content - Scrollable */}
        <div className="flex-1 overflow-y-auto max-h-[calc(90vh-140px)]">
          <div className="p-4">
            {testCases.length === 0 ? (
              <div className="flex flex-col items-center justify-center py-16">
                <div className="p-3 rounded-full bg-background-color mb-4">
                  <FlaskConical className="h-8 w-8 text-secondary" />
                </div>
                <p className="text-secondary text-center">No test cases generated yet.</p>
              </div>
            ) : (
              testCases.map((testCase, index) => {
                const isExpanded = expandedId === testCase.id;
                const isVisible = visibleTestCases.includes(testCase.id);
                return (
                  <div
                    key={testCase.id}
                    className={`mb-4 rounded-lg border transition-all duration-300 ease-out transform ${
                      isVisible ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-4'
                    } ${
                      isExpanded
                        ? 'border-blue-500/30 bg-blue-500/5 shadow-[0_0_15px_rgba(59,130,246,0.15)]'
                        : 'border-border/60 hover:border-border bg-background-color hover:shadow-[0_0_10px_rgba(91,33,182,0.12)]'
                    } hover:scale-[1.025]`}
                  >
                    <div className="p-4">
                      {/* Card Header */}
                      <div className="flex items-start justify-between">
                        <div className="flex items-start flex-1">
                          <div className="w-8 h-8 flex items-center justify-center mr-4 bg-background-secondary text-primary font-medium rounded-full flex-shrink-0 border border-border/60">
                            {index + 1}
                          </div>
                          <div className="flex-1 pr-4">
                            <h3 className="text-primary font-medium text-lg">{testCase.name}</h3>
                            <p className="text-secondary mt-1 text-sm">{testCase.description}</p>
                          </div>
                        </div>
                        <div className="flex items-center space-x-2 ml-2 flex-shrink-0">
                          <button
                            onClick={() => toggleExpand(testCase.id)}
                            className="p-2 rounded-md hover:bg-hover transition-colors"
                          >
                            {isExpanded ? (
                              <ChevronUp className="w-5 h-5 text-blue-500" />
                            ) : (
                              <ChevronDown className="w-5 h-5 text-secondary" />
                            )}
                          </button>
                          {/* Per test-case save */}
                          {createdIds?.[testCase.id] ? (
                            <CheckCircle2 className="h-5 w-5 text-green-500 flex-shrink-0" />
                          ) : savingIds?.[testCase.id] ? (
                            <Loader2 className="h-5 w-5 animate-spin text-blue-400 flex-shrink-0" />
                          ) : (
                            <button
                              className="px-3 py-1.5 bg-background-secondary border border-border/60 text-primary rounded-md hover:bg-hover transition-colors"
                              onClick={async () => {
                                if (!accessToken || !agentTemplateId) return;
                                setSavingIds((prev) => ({
                                  ...prev,
                                  [testCase.id]: true,
                                }));
                                try {
                                  // Extract assignment_defaults (from LLM generation) and map to proper assignments
                                  const { assignment_defaults, ...testCaseData } = testCase;
                                  const testCasePayload: Partial<CreateTestCase> = {
                                    ...testCaseData,
                                    assignments: [
                                      {
                                        agent_template_id: agentTemplateId,
                                        ...assignment_defaults,
                                      },
                                    ],
                                  };
                                  const res = await createTestCase(
                                    accessToken,
                                    agentTemplateId,
                                    testCasePayload,
                                  );
                                  if (res.success) {
                                    toast.success('Test case saved');
                                    setCreatedIds((prev) => ({
                                      ...prev,
                                      [testCase.id]: true,
                                    }));
                                  } else {
                                    toast.error(res.error || 'Failed to save test case');
                                  }
                                } catch (err) {
                                  toast.error(
                                    err instanceof Error ? err.message : 'Error saving test case',
                                  );
                                } finally {
                                  setSavingIds((prev) => ({
                                    ...prev,
                                    [testCase.id]: false,
                                  }));
                                }
                              }}
                            >
                              Save
                            </button>
                          )}
                        </div>
                      </div>

                      {/* Expanded section */}
                      <div
                        className={`overflow-hidden transition-all duration-300 ease-in-out ${
                          isExpanded ? 'max-h-[1000px] opacity-100' : 'max-h-0 opacity-0'
                        }`}
                      >
                        <div className="mt-6 space-y-4">
                          {/* User Scenario */}
                          {testCase.user_scenario_guide && (
                            <div className="bg-background-secondary rounded-lg p-4 border border-border/60 transition-all duration-300 hover:border-blue-500/20 hover:shadow-[0_0_10px_rgba(59,130,246,0.1)]">
                              <div className="flex items-center mb-3 text-blue-500">
                                <div className="p-1.5 bg-blue-500/10 rounded-md mr-2">
                                  <BookOpen className="w-4 h-4" />
                                </div>
                                <h4 className="font-medium">User Scenario Guide</h4>
                              </div>
                              <p className="text-secondary text-sm leading-relaxed whitespace-pre-wrap">
                                {testCase.user_scenario_guide}
                              </p>
                            </div>
                          )}

                          {/* Failure conditions */}
                          {testCase.when_to_fail && testCase.when_to_fail.length > 0 && (
                            <div className="bg-background-secondary rounded-lg p-4 border border-border/60 transition-all duration-300 hover:border-red-500/20 hover:shadow-[0_0_10px_rgba(239,68,68,0.1)]">
                              <div className="flex items-center mb-3 text-red-400">
                                <div className="p-1.5 bg-red-500/10 rounded-md mr-2">
                                  <AlertCircle className="w-4 h-4" />
                                </div>
                                <h4 className="font-medium">Failure Conditions</h4>
                              </div>
                              <ul className="space-y-3">
                                {testCase.when_to_fail.map((condition, idx) => (
                                  <li key={idx} className="flex items-start text-secondary text-sm">
                                    <div className="min-w-5 mr-2.5 mt-0.5">
                                      <div className="w-4 h-4 rounded-full border border-red-500/60 flex items-center justify-center bg-red-500/10">
                                        <XCircle className="w-3 h-3 text-red-500/90" />
                                      </div>
                                    </div>
                                    <span className="leading-tight">{condition}</span>
                                  </li>
                                ))}
                              </ul>
                            </div>
                          )}

                          {/* Variable store overrides - from assignment matching this agent template */}
                          <VariableStoreOverridesSection
                            testCase={testCase}
                            agentTemplateId={agentTemplateId}
                          />

                          {/* Metadata row */}
                          {(testCase.max_steps || testCase.simulations_per_run) && (
                            <div className="flex items-center space-x-4 text-secondary text-sm">
                              {testCase.max_steps && (
                                <div className="flex items-center bg-background-secondary rounded-lg px-3 py-2 border border-border/60 transition-all duration-200 hover:border-purple-500/20 hover:shadow-[0_0_10px_rgba(168,85,247,0.1)]">
                                  <Hash className="w-4 h-4 mr-2 text-purple-400" />
                                  <span className="mr-2">Max Steps</span>
                                  <span className="px-2 py-0.5 bg-purple-500/10 rounded-md text-purple-300 font-medium">
                                    {testCase.max_steps}
                                  </span>
                                </div>
                              )}
                              {testCase.simulations_per_run && (
                                <div className="flex items-center bg-background-secondary rounded-lg px-3 py-2 border border-border/60 transition-all duration-200 hover:border-green-500/20 hover:shadow-[0_0_10px_rgba(34,197,94,0.1)]">
                                  <Clock className="w-4 h-4 mr-2 text-green-400" />
                                  <span className="mr-2">Simulations</span>
                                  <span className="px-2 py-0.5 bg-green-500/10 rounded-md text-green-300 font-medium">
                                    {testCase.simulations_per_run}
                                  </span>
                                </div>
                              )}
                            </div>
                          )}
                        </div>
                      </div>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>

        {/* Footer */}
        <div className="sticky bottom-0 flex justify-end p-5 border-t border-border/70 bg-background-color/95 backdrop-blur-sm">
          <button
            onClick={onClose}
            className="px-4 py-2 mr-3 bg-background-secondary border border-border/60 text-primary rounded-md hover:bg-hover transition-colors"
          >
            Close
          </button>
          {testCases.length > 0 && (
            <Button
              onClick={handleSaveBulk}
              disabled={isSavingBulk}
              className="flex items-center bg-blue-600 text-white hover:bg-blue-500 shadow-md shadow-blue-900/20"
            >
              {isSavingBulk ? (
                <>
                  <Loader2 className="h-4 w-4 mr-2 animate-spin" /> Saving…
                </>
              ) : (
                <>
                  <CheckCircle2 className="h-4 w-4 mr-2" /> Save Test Cases
                </>
              )}
            </Button>
          )}
        </div>
      </DialogContent>
    </Dialog>
  );
};
