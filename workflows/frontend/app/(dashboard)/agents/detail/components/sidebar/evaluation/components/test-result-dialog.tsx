import { TestResult, TestResultStatus, SimulationResult } from '@/app/(dashboard)/agents/types';
import { Badge } from '@/components/ui/badge';
import { toast } from 'sonner';
import { Button } from '@/components/ui/button';
import { useState, useRef, useEffect, useMemo, useCallback } from 'react';
import { OpenAIMessageList } from '@/components/ui/chat/open-ai-message-list';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { TestStatusBadge } from '@/app/components/badges/test-status-badge';
import { FailedSimulationCard } from './failed-simulation-card';
import { FormattedReasoning } from './formatted-reasoning';
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
import {
  Info,
  ChevronLeft,
  ChevronRight,
  ChevronsUpDown,
  Loader2,
  ArrowUp,
  ArrowDown,
  ArrowRight,
  ArrowLeft,
} from 'lucide-react';
import { cn } from '@/lib/utils';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import { getTickets } from '@/app/(dashboard)/tickets/actions';
import { normalizeMessagesForDisplay } from '@/app/(dashboard)/tickets/utils/normalizeMessagesForDisplay';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { useActiveTeamHeader } from '@/hooks/useTeams';
import { isUserTyping } from '@/lib/keyboard';
import { useKeyboardShortcut } from '@/lib/keyboard/shortcuts';

interface TestResultDialogProps {
  testResult: TestResult;
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
  // Navigation controls
  onNavigatePrev?: () => void;
  onNavigateNext?: () => void;
}

const TestResultDialog = ({
  testResult,
  isOpen,
  onOpenChange,
  onNavigatePrev,
  onNavigateNext,
}: TestResultDialogProps) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeTeamId = useActiveTeamHeader();
  const jumpToFailedShortcut = useKeyboardShortcut('f');

  // Calculate overall status and statistics
  const simulationResults = testResult.simulation_results || [];
  const passedCount = simulationResults.filter(
    (sim) => sim.status === TestResultStatus.PASSED,
  ).length;

  const totalCount = simulationResults.length;
  const pass_rate = totalCount > 0 ? Math.round((passedCount / totalCount) * 100) : 0;

  // Sort simulations and get the first one's index - memoized to prevent recreation on every render
  const sortedSimulations = useMemo(() => {
    return [...simulationResults].sort((a, b) => {
      const statusOrder = {
        [TestResultStatus.FAILED]: 0,
        [TestResultStatus.DEVIATED]: 1,
        [TestResultStatus.PASSED]: 2,
        [TestResultStatus.CANCELLED]: 3,
      };
      return statusOrder[a.status] - statusOrder[b.status];
    });
  }, [simulationResults]);

  const firstSimulationIndex =
    sortedSimulations.length > 0 ? simulationResults.indexOf(sortedSimulations[0]) : 0;
  const [activeTab, setActiveTab] = useState(
    simulationResults.length > 0 ? `simulation-${firstSimulationIndex}` : '',
  );

  // Reset activeTab when switching between test results
  useEffect(() => {
    const newSortedSimulations = [...simulationResults].sort((a, b) => {
      const statusOrder = {
        [TestResultStatus.FAILED]: 0,
        [TestResultStatus.DEVIATED]: 1,
        [TestResultStatus.PASSED]: 2,
        [TestResultStatus.CANCELLED]: 3,
      };
      return statusOrder[a.status] - statusOrder[b.status];
    });
    const newFirstSimulationIndex =
      newSortedSimulations.length > 0 ? simulationResults.indexOf(newSortedSimulations[0]) : 0;
    setActiveTab(simulationResults.length > 0 ? `simulation-${newFirstSimulationIndex}` : '');
  }, [testResult.id]); // Only reset when switching to different test result

  // Refs and state for scroll controls
  const scrollContainerRef = useRef<HTMLDivElement>(null);
  const [showLeftArrow, setShowLeftArrow] = useState(false);
  const [showRightArrow, setShowRightArrow] = useState(false);

  // Original transcript (from baseline voice call) state
  const [originalMessages, setOriginalMessages] = useState<any[] | null>(null);
  const [isOriginalLoading, setIsOriginalLoading] = useState(false);
  const [compareOriginal, setCompareOriginal] = useState(false);
  const testCaseMeta = testResult?.test_case?.metadata || {};
  function getOriginalTicketContext(meta: any): {
    id?: string;
    medium: 'voice' | 'chat' | 'email';
  } {
    const medium =
      (meta?.ticket_medium as string) === 'chat'
        ? 'chat'
        : (meta?.ticket_medium as string) === 'email'
          ? 'email'
          : 'voice';
    const id = (meta?.baseline_conversation_id ||
      meta?.id ||
      meta?.call_id ||
      meta?.conversation_id) as string | undefined;
    return { id, medium };
  }
  const { id: originalId, medium: originalMedium } = getOriginalTicketContext(testCaseMeta);

  // Check scroll position and update arrow visibility
  const checkScrollPosition = () => {
    const container = scrollContainerRef.current;
    if (container) {
      const isAtStart = container.scrollLeft <= 0;
      const isAtEnd = container.scrollLeft >= container.scrollWidth - container.clientWidth - 1;
      setShowLeftArrow(!isAtStart);
      setShowRightArrow(!isAtEnd);
    }
  };

  // Scroll handlers
  const scrollLeft = () => {
    if (scrollContainerRef.current) {
      scrollContainerRef.current.scrollBy({ left: -200, behavior: 'smooth' });
    }
  };

  const scrollRight = () => {
    if (scrollContainerRef.current) {
      scrollContainerRef.current.scrollBy({ left: 200, behavior: 'smooth' });
    }
  };

  // Check scroll position on mount and when simulations change
  useEffect(() => {
    checkScrollPosition();
    // Add resize observer to handle window resizing
    const resizeObserver = new ResizeObserver(checkScrollPosition);
    if (scrollContainerRef.current) {
      resizeObserver.observe(scrollContainerRef.current);
    }
    return () => resizeObserver.disconnect();
  }, [simulationResults]);

  // Prefetch original transcript if a baseline id exists
  useEffect(() => {
    let cancelled = false;
    async function fetchOriginal() {
      if (!originalId || !accessToken) return;
      setIsOriginalLoading(true);
      try {
        const now = Date.now();
        const fourYearsMs = 4 * 365 * 24 * 60 * 60 * 1000;
        const filter = {
          ticket_medium: originalMedium,
          time_range: {
            start_time: now - fourYearsMs,
            end_time: now,
            lookback: 'custom',
            timezone: 'UTC',
          },
          // Direct exact match using the canonical ID per medium
          conversation_ids: [originalId],
          team_id: activeTeamId,
          page: 1,
          items_per_page: 1,
        } as any;

        const resp = await getTickets(accessToken, filter);
        const ticket = Array.isArray(resp?.tickets) ? resp.tickets[0] : null;
        const msgs = ticket?.messages || [];
        if (!cancelled) setOriginalMessages(normalizeMessagesForDisplay(msgs));
      } catch (err) {
        if (!cancelled) {
          setOriginalMessages(null);
        }
      } finally {
        if (!cancelled) setIsOriginalLoading(false);
      }
    }
    fetchOriginal();
    return () => {
      cancelled = true;
    };
  }, [originalId, originalMedium, accessToken, activeTeamId]);

  // Get failed simulations for quick navigation - memoized
  const failedSimulations = useMemo(() => {
    return sortedSimulations.filter((sim) => sim.status === TestResultStatus.FAILED);
  }, [sortedSimulations]);

  // Memoize navigation helper to prevent recreating on every render
  const navigateToSimulation = useCallback(
    (simulation: SimulationResult) => {
      const originalIndex = simulationResults.indexOf(simulation);
      if (originalIndex >= 0) {
        const newTab = `simulation-${originalIndex}`;
        setActiveTab(newTab);
        setTimeout(() => {
          const activeElement = document.querySelector(`[value="${newTab}"]`);
          activeElement?.scrollIntoView({
            behavior: 'smooth',
            block: 'nearest',
            inline: 'center',
          });
        }, 100);
      }
    },
    [simulationResults],
  );

  // Handle keyboard navigation
  useEffect(() => {
    if (!isOpen) return;

    const handleKeyDown = (e: KeyboardEvent) => {
      // Prevent navigation when user is typing in form fields
      if (isUserTyping(e)) return;

      // Find current position in sorted array
      const currentOriginalIndex = parseInt(activeTab.replace('simulation-', ''));
      const currentSortedIndex = sortedSimulations.findIndex(
        (sim) => simulationResults.indexOf(sim) === currentOriginalIndex,
      );

      if (e.key === 'ArrowLeft' && currentSortedIndex > 0) {
        // Move to previous in sorted order
        navigateToSimulation(sortedSimulations[currentSortedIndex - 1]);
      } else if (e.key === 'ArrowRight' && currentSortedIndex < sortedSimulations.length - 1) {
        // Move to next in sorted order
        navigateToSimulation(sortedSimulations[currentSortedIndex + 1]);
      } else if (e.key === 'ArrowUp' && onNavigatePrev) {
        e.preventDefault();
        onNavigatePrev();
      } else if (e.key === 'ArrowDown' && onNavigateNext) {
        e.preventDefault();
        onNavigateNext();
      } else if (e.key === 'f' && (e.ctrlKey || e.metaKey)) {
        // Ctrl/Cmd + F: Jump to next failed simulation
        e.preventDefault();
        if (failedSimulations.length > 0) {
          const currentFailedIndex = failedSimulations.findIndex(
            (sim) => simulationResults.indexOf(sim) === currentOriginalIndex,
          );
          if (currentFailedIndex === -1 || currentFailedIndex === failedSimulations.length - 1) {
            // Not on a failed sim or on last failed sim, go to first
            navigateToSimulation(failedSimulations[0]);
          } else {
            // Go to next failed
            navigateToSimulation(failedSimulations[currentFailedIndex + 1]);
          }
        }
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [
    isOpen,
    activeTab,
    sortedSimulations,
    simulationResults,
    failedSimulations,
    navigateToSimulation,
    onNavigatePrev,
    onNavigateNext,
  ]);

  return (
    <>
      <style jsx global>{`
        .scrollbar-hide::-webkit-scrollbar {
          display: none;
        }
        .test-result-dialog-content > button.absolute.right-4.top-4 {
          display: none !important;
        }
        .test-case-dialog-content > button.absolute.right-4.top-4 {
          display: none !important;
        }
      `}</style>
      <Dialog open={isOpen} onOpenChange={onOpenChange}>
        <DialogContent className="w-[100vw] h-[100vh] sm:min-w-[85vw] sm:min-h-[90vh] sm:max-h-[90vh] sm:h-auto sm:w-auto rounded-none sm:rounded-lg p-0 flex flex-col bg-neutral-950 border-neutral-800 test-result-dialog-content">
          <DialogHeader className="px-4 sm:px-8 py-4 sm:py-6 border-b border-neutral-800 flex-shrink-0">
            <DialogTitle className="flex items-center justify-between w-full">
              <div className="flex items-center gap-4">
                <h2 className="text-xl font-medium text-neutral-100">
                  {testResult.test_case.name}
                </h2>

                {/* Test Case Details Popover */}
                <TooltipProvider>
                  <Popover>
                    <Tooltip>
                      <TooltipTrigger asChild>
                        <PopoverTrigger asChild>
                          <Button
                            variant="ghost"
                            size="sm"
                            className="h-5 w-5 p-0 hover:bg-transparent opacity-60 hover:opacity-100 transition-opacity"
                          >
                            <Info className="h-3.5 w-3.5 text-neutral-400" />
                          </Button>
                        </PopoverTrigger>
                      </TooltipTrigger>
                      <TooltipContent
                        side="bottom"
                        className="bg-neutral-900 border-neutral-700 text-neutral-100"
                      >
                        <p>View test case details</p>
                      </TooltipContent>
                    </Tooltip>
                    <PopoverContent
                      className="w-[480px] max-h-[500px] overflow-hidden bg-black border border-neutral-800 shadow-2xl"
                      align="start"
                      side="bottom"
                      sideOffset={5}
                    >
                      <div className="overflow-y-auto max-h-[500px] p-6 space-y-6">
                        {/* Call ID */}
                        {originalId && (
                          <div>
                            <h4 className="text-xs font-semibold uppercase tracking-wider text-neutral-500 mb-2">
                              {originalMedium === 'voice' ? 'Call ID' : 'Conversation ID'}
                            </h4>
                            <Badge variant="outline" className="text-xs text-neutral-400">
                              {originalId as string}
                            </Badge>
                          </div>
                        )}

                        {/* Test Description */}
                        {testResult.test_case.description && (
                          <div>
                            <h4 className="text-xs font-semibold uppercase tracking-wider text-neutral-500 mb-2">
                              Description
                            </h4>
                            <p className="text-sm text-neutral-200 leading-relaxed">
                              {testResult.test_case.description}
                            </p>
                          </div>
                        )}

                        {/* User Scenario */}
                        {testResult.test_case.user_scenario_guide && (
                          <div>
                            <h4 className="text-xs font-semibold uppercase tracking-wider text-neutral-500 mb-2">
                              User Scenario
                            </h4>
                            <p className="text-sm text-neutral-200 leading-relaxed whitespace-pre-wrap font-mono bg-neutral-900 p-3 rounded">
                              {testResult.test_case.user_scenario_guide}
                            </p>
                          </div>
                        )}

                        {/* Failure Conditions */}
                        {testResult.test_case.when_to_fail &&
                          testResult.test_case.when_to_fail.length > 0 && (
                            <div>
                              <h4 className="text-xs font-semibold uppercase tracking-wider text-neutral-500 mb-3">
                                When Test Should Fail
                              </h4>
                              <div className="space-y-2">
                                {testResult.test_case.when_to_fail.map((condition, index) => (
                                  <div key={index} className="flex items-start gap-3">
                                    <div className="w-1.5 h-1.5 rounded-full bg-red-500 mt-1.5 flex-shrink-0" />
                                    <p className="text-sm text-neutral-200 leading-relaxed">
                                      {condition}
                                    </p>
                                  </div>
                                ))}
                              </div>
                            </div>
                          )}
                      </div>
                    </PopoverContent>
                  </Popover>
                </TooltipProvider>

                <span className="text-sm text-neutral-400">{pass_rate}% pass rate</span>
              </div>
              <div className="ml-auto flex items-center gap-2">
                {/* Navigation hints */}
                {(sortedSimulations.length > 1 || onNavigatePrev || onNavigateNext) && (
                  <div className="hidden sm:flex items-center text-xs text-neutral-500 mr-1 whitespace-nowrap">
                    <span className="mr-1">Use</span>
                    {sortedSimulations.length > 1 && (
                      <>
                        <span className="mx-0.5 inline-flex items-center justify-center w-5 h-5 border border-neutral-700 rounded">
                          <ArrowLeft className="h-3 w-3" />
                        </span>
                        <span className="mx-0.5 inline-flex items-center justify-center w-5 h-5 border border-neutral-700 rounded">
                          <ArrowRight className="h-3 w-3" />
                        </span>
                      </>
                    )}
                    {(onNavigatePrev || onNavigateNext) && (
                      <>
                        <span className="mx-0.5 inline-flex items-center justify-center w-5 h-5 border border-neutral-700 rounded">
                          <ArrowUp className="h-3 w-3" />
                        </span>
                        <span className="mx-0.5 inline-flex items-center justify-center w-5 h-5 border border-neutral-700 rounded">
                          <ArrowDown className="h-3 w-3" />
                        </span>
                      </>
                    )}
                    <span className="ml-0.5"> to navigate</span>
                  </div>
                )}

                <Button
                  variant="ghost"
                  size="icon"
                  onClick={() => onOpenChange(false)}
                  aria-label="Close"
                  className="h-8 w-8 text-neutral-400 hover:text-neutral-100 hover:bg-neutral-800"
                >
                  ✕
                </Button>
              </div>
            </DialogTitle>
          </DialogHeader>

          <div className="px-4 sm:px-8 overflow-y-auto flex-grow">
            <div className="space-y-6">
              {/* Tabs Section */}
              <div>
                <Tabs
                  value={activeTab}
                  onValueChange={setActiveTab}
                  className="flex flex-col h-full [&_[role=tabpanel]]:!bg-transparent [&_[data-state]]:!bg-transparent"
                >
                  <div className="sticky -top-1 z-10 bg-neutral-950 border-b border-neutral-800 pt-4">
                    <div className="relative flex items-center">
                      {/* Dropdown for many simulations */}
                      {totalCount > 15 && (
                        <DropdownMenu>
                          <DropdownMenuTrigger asChild>
                            <Button
                              variant="outline"
                              size="sm"
                              className="mr-4 h-8 border-neutral-800 bg-neutral-900 hover:bg-neutral-800 text-neutral-300"
                            >
                              <ChevronsUpDown className="h-3 w-3 mr-2" />
                              Jump to simulation
                            </Button>
                          </DropdownMenuTrigger>
                          <DropdownMenuContent
                            align="start"
                            className="max-h-96 overflow-y-auto bg-neutral-900 border-neutral-800"
                          >
                            {sortedSimulations.map((simulation, index) => {
                              const originalIndex = simulationResults.indexOf(simulation);
                              return (
                                <DropdownMenuItem
                                  key={originalIndex}
                                  onClick={() => {
                                    const newTab = `simulation-${originalIndex}`;
                                    setActiveTab(newTab);
                                    setTimeout(() => {
                                      const activeElement = document.querySelector(
                                        `[value="${newTab}"]`,
                                      );
                                      activeElement?.scrollIntoView({
                                        behavior: 'smooth',
                                        block: 'nearest',
                                        inline: 'center',
                                      });
                                    }, 100);
                                  }}
                                  className="flex items-center gap-3 py-2 cursor-pointer hover:bg-neutral-800"
                                >
                                  <TestStatusBadge status={simulation.status} />
                                  <span className="text-sm text-neutral-300">
                                    Simulation {originalIndex + 1}
                                  </span>
                                </DropdownMenuItem>
                              );
                            })}
                          </DropdownMenuContent>
                        </DropdownMenu>
                      )}

                      {/* Left scroll button */}
                      <button
                        onClick={scrollLeft}
                        className={cn(
                          'absolute left-0 z-20 h-10 w-10 flex items-center justify-center bg-gradient-to-r from-neutral-950 via-neutral-950 to-transparent',
                          'transition-opacity duration-200',
                          showLeftArrow ? 'opacity-100' : 'opacity-0 pointer-events-none',
                        )}
                        aria-label="Scroll left"
                      >
                        <ChevronLeft className="h-4 w-4 text-neutral-400 hover:text-neutral-100" />
                      </button>

                      {/* Scrollable tabs container */}
                      <div
                        ref={scrollContainerRef}
                        className="flex-1 overflow-x-auto scrollbar-hide"
                        onScroll={checkScrollPosition}
                        style={{
                          scrollbarWidth: 'none',
                          msOverflowStyle: 'none',
                        }}
                      >
                        <TabsList className="inline-flex gap-6 !bg-transparent h-auto p-0 border-0 rounded-none min-w-max px-10">
                          {sortedSimulations.map((simulation, index) => {
                            const originalIndex = simulationResults.indexOf(simulation);
                            return (
                              <TabsTrigger
                                key={originalIndex}
                                value={`simulation-${originalIndex}`}
                                className="text-neutral-400 data-[state=active]:text-neutral-100 data-[state=active]:border-b-2 data-[state=active]:border-neutral-100 !bg-transparent hover:text-neutral-200 focus:outline-none focus-visible:outline-none focus-visible:ring-0 focus-visible:ring-offset-0 px-2 rounded-none flex items-center gap-2 pb-3 transition-colors whitespace-nowrap"
                              >
                                <TestStatusBadge status={simulation.status} />
                                <span className="text-sm font-medium">
                                  Simulation {originalIndex + 1}
                                </span>
                              </TabsTrigger>
                            );
                          })}
                        </TabsList>
                      </div>

                      {/* Right scroll button */}
                      <button
                        onClick={scrollRight}
                        className={cn(
                          'absolute right-0 z-20 h-10 w-10 flex items-center justify-center bg-gradient-to-l from-neutral-950 via-neutral-950 to-transparent',
                          'transition-opacity duration-200',
                          showRightArrow ? 'opacity-100' : 'opacity-0 pointer-events-none',
                        )}
                        aria-label="Scroll right"
                      >
                        <ChevronRight className="h-4 w-4 text-neutral-400 hover:text-neutral-100" />
                      </button>
                    </div>
                  </div>

                  {simulationResults.map((simulation, index) => (
                    <TabsContent
                      key={index}
                      value={`simulation-${index}`}
                      className="mt-6 space-y-6 focus:outline-none"
                    >
                      {/* Session ID */}
                      {simulation.session_id && (
                        <div className="mb-4 flex items-center gap-2">
                          <h4 className="text-xs font-semibold uppercase tracking-wider text-neutral-500">
                            Session
                          </h4>
                          <code className="px-1.5 py-0.5 rounded bg-neutral-900 border border-neutral-800 text-neutral-300">
                            {simulation.session_id}
                          </code>
                          <Button
                            variant="ghost"
                            size="sm"
                            className="h-7 px-2 text-neutral-300"
                            onClick={async () => {
                              try {
                                await navigator.clipboard.writeText(
                                  simulation.session_id as string,
                                );
                                toast.success('Session ID copied');
                              } catch (err) {
                                toast.error('Failed to copy Session ID');
                              }
                            }}
                          >
                            Copy
                          </Button>
                        </div>
                      )}
                      {/* Reasoning */}
                      {simulation.status_reasoning && (
                        <div className="mb-6">
                          <h4 className="text-xs font-semibold uppercase tracking-wider text-neutral-500 mb-3">
                            Analysis
                          </h4>
                          <div className="bg-neutral-900/50 rounded-lg p-4 border border-neutral-800/50">
                            <FormattedReasoning text={simulation.status_reasoning} />
                          </div>
                        </div>
                      )}

                      {/* Messages Section */}
                      <div>
                        <div className="flex items-center justify-between mb-3 gap-2 flex-wrap">
                          <h4 className="text-xs font-semibold uppercase tracking-wider text-neutral-500">
                            Conversation
                          </h4>
                          {originalId && (
                            <Button
                              type="button"
                              size="sm"
                              variant={compareOriginal ? 'default' : 'outline'}
                              className="h-8 px-3"
                              aria-pressed={compareOriginal}
                              onClick={() => setCompareOriginal((v) => !v)}
                            >
                              {compareOriginal ? (
                                <>
                                  <span className="hidden sm:inline">Show simulation only</span>
                                  <span className="sm:hidden">Simulation only</span>
                                </>
                              ) : (
                                <>
                                  <span className="hidden sm:inline">
                                    Compare with original transcript
                                  </span>
                                  <span className="sm:hidden">Compare</span>
                                </>
                              )}
                            </Button>
                          )}
                        </div>

                        {compareOriginal && originalId ? (
                          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                            <div className="border border-neutral-800 rounded-lg p-3 bg-neutral-900/40">
                              <div className="text-xs font-semibold uppercase tracking-wider text-neutral-500 mb-2">
                                Simulation
                              </div>
                              {/* Special card for failed simulations with no conversation */}
                              {simulation.status === TestResultStatus.FAILED &&
                              (!simulation.generated_conversation ||
                                simulation.generated_conversation.length === 0) ? (
                                <FailedSimulationCard />
                              ) : (
                                <OpenAIMessageList
                                  messages={simulation.generated_conversation as any[]}
                                  showTimestamps={false}
                                  showToolCalls={true}
                                />
                              )}
                            </div>
                            <div className="border border-neutral-800 rounded-lg p-3 bg-neutral-900/40">
                              <div className="text-xs font-semibold uppercase tracking-wider text-neutral-500 mb-2">
                                Original Transcript
                              </div>
                              {isOriginalLoading ? (
                                <div className="flex justify-center items-center py-6">
                                  <Loader2 className="h-5 w-5 animate-spin text-neutral-400" />
                                </div>
                              ) : originalMessages && originalMessages.length > 0 ? (
                                <OpenAIMessageList
                                  messages={originalMessages as any[]}
                                  showTimestamps={false}
                                  showToolCalls={true}
                                />
                              ) : (
                                <div className="text-sm text-neutral-500">
                                  No original transcript found.
                                </div>
                              )}
                            </div>
                          </div>
                        ) : (
                          <div className="overflow-y-auto">
                            {/* Special card for failed simulations with no conversation */}
                            {simulation.status === TestResultStatus.FAILED &&
                            (!simulation.generated_conversation ||
                              simulation.generated_conversation.length === 0) ? (
                              <FailedSimulationCard />
                            ) : (
                              <OpenAIMessageList
                                messages={simulation.generated_conversation as any[]}
                                showTimestamps={false}
                                showToolCalls={true}
                              />
                            )}
                          </div>
                        )}
                      </div>
                    </TabsContent>
                  ))}
                </Tabs>
              </div>
            </div>
          </div>

          <div className="px-4 sm:px-8 py-4 sm:py-5 border-t border-neutral-800 bg-neutral-950/50 flex justify-between items-center flex-shrink-0">
            <div className="flex items-center gap-4">
              <div className="text-sm text-neutral-400">
                {passedCount} of {totalCount} simulations passed
              </div>
              {totalCount > 5 && (
                <div className="text-xs text-neutral-500">
                  {totalCount > 15
                    ? 'Use arrow keys, scroll, or dropdown to navigate'
                    : 'Use arrow keys or scroll to navigate'}
                  {failedSimulations.length > 0 && ` • ${jumpToFailedShortcut} to jump to failed`}
                </div>
              )}
            </div>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => onOpenChange(false)}
              className="text-neutral-400 hover:text-neutral-100 hover:bg-neutral-800"
            >
              Close
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </>
  );
};

export default TestResultDialog;
