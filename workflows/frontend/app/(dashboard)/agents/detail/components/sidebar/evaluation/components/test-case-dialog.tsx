import {
  TestCase,
  TestCaseAssignment,
  CreateTestCase,
  UpdateTestCase,
  OpenAIMessage,
  ContentItem,
  TextInput,
  ImageInput,
  ToolCall,
  Agent,
} from '@/app/(dashboard)/agents/types';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { useState, useCallback, useEffect, useRef } from 'react';
import { useSearchParams } from 'next/navigation';
import {
  Loader2,
  Save,
  Trash2,
  HelpCircle,
  Plus,
  X,
  ArrowUp,
  ArrowDown,
  Upload,
} from 'lucide-react';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import {
  runLitmusTests,
  updateTestCase,
  createTestCase,
  publishTestCase,
} from '@/app/(dashboard)/agents/actions';
import { Textarea } from '@/components/ui/textarea';
import { Input } from '@/components/ui/input';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { OpenAIMessageList } from '@/components/ui/chat/open-ai-message-list';
import useIsMemberRole from '@/hooks/auth/useIsMemberRole';
import { BodySmall } from '@/components/typography/brand';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { toast } from 'sonner';
import { MultiSelectDropdown } from '@/components/ui/MultiSelectDropdownMenu';
import { selectedAgentAtom, selectedChannelAtom } from '@/jotai/agents';
import { Switch } from '@/components/ui/switch';
import { isUserTyping } from '@/lib/keyboard';

interface TestCaseDialogProps {
  mode?: 'edit' | 'create';
  testCase?: Partial<TestCase>;
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
  onCreated?: () => void;
  onTestCaseUpdated?: () => void;
  agent?: Agent; // Optional agent override for ticket contexts
  // Navigation controls
  onNavigatePrev?: () => void;
  onNavigateNext?: () => void;
}

interface AreStringSetsEqualArgsIface {
  a?: string[] | null;
  b?: string[] | null;
}

const areStringSetsEqual = (args: AreStringSetsEqualArgsIface): boolean => {
  const { a, b } = args;
  const aSet = new Set((Array.isArray(a) ? a : []).filter((v) => typeof v === 'string'));
  const bSet = new Set((Array.isArray(b) ? b : []).filter((v) => typeof v === 'string'));
  if (aSet.size !== bSet.size) return false;
  let allIncluded = true;
  aSet.forEach((value) => {
    if (!bSet.has(value)) {
      allIncluded = false;
    }
  });
  return allIncluded;
};

/**
 * Get the assignment for the current agent template from a test case.
 * Returns empty defaults if no assignment found.
 */
const getAssignmentForAgent = (
  testCase: Partial<TestCase> | undefined,
  agentTemplateId: string | undefined,
): Partial<TestCaseAssignment> => {
  // Find assignment for this agent template
  const assignment = testCase?.assignments?.find((a) => a.agent_template_id === agentTemplateId);

  // Return assignment or empty defaults
  return (
    assignment ?? {
      variable_store_overrides: {},
      initialization_values: {},
      real_tool_allow_list: [],
      run_initialization_code: false,
    }
  );
};

interface ToolCallEditorProps {
  toolCall: ToolCall;
  onChange: (updatedToolCall: ToolCall) => void;
  onDelete: () => void;
}

const ToolCallEditor = ({ toolCall, onChange, onDelete }: ToolCallEditorProps) => {
  // Parse and format JSON for editing
  const isMember = useIsMemberRole();
  const [argumentsError, setArgumentsError] = useState<string | null>(null);

  const handleNameChange = (name: string) => {
    onChange({
      ...toolCall,
      function: {
        ...toolCall.function,
        name,
      },
    });
  };

  const handleArgumentsChange = (argumentsStr: string) => {
    try {
      // Validate JSON
      JSON.parse(argumentsStr);
      setArgumentsError(null);

      onChange({
        ...toolCall,
        function: {
          ...toolCall.function,
          arguments: argumentsStr,
        },
      });
    } catch (error) {
      setArgumentsError('Invalid JSON format');
    }
  };

  return (
    <div className="border border-border rounded-md p-3 mb-3 bg-neutral-900/40">
      <div className="flex justify-between items-center mb-2">
        <h5 className="text-sm font-medium text-primary-foreground">Tool Call</h5>
        <Button
          size="icon"
          variant="ghost"
          onClick={onDelete}
          className="h-6 w-6 text-destructive hover:text-destructive/80"
          disabled={isMember}
        >
          <Trash2 className="h-4 w-4" />
        </Button>
      </div>

      <div className="space-y-3">
        <div>
          <label className="block text-xs text-muted-foreground mb-1">Function Name</label>
          <Input
            value={toolCall.function.name}
            onChange={(e) => handleNameChange(e.target.value)}
            className="bg-neutral-900/60 text-sm"
          />
        </div>

        <div>
          <label className="block text-xs text-muted-foreground mb-1">Arguments (JSON)</label>
          <Textarea
            value={toolCall.function.arguments}
            onChange={(e) => handleArgumentsChange(e.target.value)}
            className="bg-neutral-900/60 text-sm h-24 font-mono"
          />
          {argumentsError && (
            <span className="text-xs text-destructive mt-1 block">{argumentsError}</span>
          )}
        </div>
      </div>
    </div>
  );
};

// Helper function to render tool calls
const renderToolCalls = (
  toolCalls: ToolCall[] | null | undefined,
  isEditing: boolean = false,
  onChange?: (toolCalls: ToolCall[]) => void,
) => {
  if (!toolCalls || toolCalls.length === 0) {
    if (isEditing) {
      return (
        <div className="text-sm text-muted-foreground italic mb-2">No tool calls added yet.</div>
      );
    }
    return null;
  }

  if (isEditing) {
    return (
      <div className="space-y-1">
        {toolCalls.map((toolCall, index) => (
          <ToolCallEditor
            key={toolCall.id || index}
            toolCall={toolCall}
            onChange={(updatedToolCall) => {
              if (onChange) {
                const updatedToolCalls = [...toolCalls];
                updatedToolCalls[index] = updatedToolCall;
                onChange(updatedToolCalls);
              }
            }}
            onDelete={() => {
              if (onChange) {
                const updatedToolCalls = toolCalls.filter((_, i) => i !== index);
                onChange(updatedToolCalls);
              }
            }}
          />
        ))}
      </div>
    );
  }

  // Display view for tool calls
  return (
    <div className="space-y-2 mt-2">
      <div className="text-xs font-semibold text-muted-foreground">Tool Calls:</div>
      {toolCalls.map((toolCall, index) => (
        <div key={toolCall.id || index} className="rounded bg-neutral-900/50 p-2 text-sm">
          <div className="font-semibold text-primary-foreground">{toolCall.function.name}</div>
          <pre className="text-xs overflow-auto bg-neutral-950/70 p-1 rounded mt-1 max-h-32 whitespace-pre-wrap">
            {toolCall.function.arguments}
          </pre>
        </div>
      ))}
    </div>
  );
};

// Helper function to render message content
const renderMessageContent = (
  content: OpenAIMessage['content'],
  isEditing: boolean = false,
  onChange?: (content: OpenAIMessage['content']) => void,
) => {
  if (!content) return null;

  if (isEditing) {
    if (typeof content === 'string') {
      return (
        <Textarea
          className="w-full min-h-[100px] text-sm"
          value={content}
          onChange={(e) => onChange && onChange(e.target.value)}
        />
      );
    }

    if (Array.isArray(content)) {
      // For array content, we'll need to handle complex editing in the future
      // For now, just convert to string for simple text items
      const textItems = content.filter((item) => item.type === 'text');
      if (textItems.length === content.length) {
        const textContent = textItems.map((item) => (item as TextInput).text).join('\n');
        return (
          <Textarea
            className="w-full min-h-[100px] text-sm"
            value={textContent}
            onChange={(e) => {
              // Convert back to array format
              const newContent: ContentItem[] = [
                {
                  type: 'text',
                  text: e.target.value,
                },
              ];
              onChange && onChange(newContent);
            }}
          />
        );
      }
      return <span className="text-yellow-500">Complex content editing not supported yet</span>;
    }

    return <span className="text-red-500">Unsupported content format for editing</span>;
  }

  if (typeof content === 'string') {
    return <span className="break-words">{content}</span>;
  }

  if (Array.isArray(content)) {
    return (
      <span className="break-words">
        {content.map((item: ContentItem, idx: number) => {
          if (item.type === 'text' && 'text' in item) {
            return <div key={idx}>{(item as TextInput).text}</div>;
          }
          if (item.type === 'image_url' && 'image_url' in item) {
            return (
              <img
                key={idx}
                src={(item as ImageInput).image_url.url}
                alt="Test case image"
                className="max-w-xs max-h-xs my-1 rounded"
              />
            );
          }
          return null;
        })}
      </span>
    );
  }

  return <span className="break-words text-red-500">Unsupported content format</span>;
};

const StepStatusBadge = ({
  shouldPass,
  onChange,
}: {
  shouldPass: boolean;
  onChange?: (value: boolean) => void;
}) => {
  const handleClick = () => {
    onChange && onChange(!shouldPass);
  };

  if (shouldPass) {
    return (
      <Badge
        className="bg-green-950/20 text-green-400 hover:bg-green-950/30 border-green-900 cursor-pointer"
        onClick={handleClick}
      >
        Should Pass
      </Badge>
    );
  }
  return (
    <Badge
      className="bg-red-950/20 text-red-400 hover:bg-red-950/30 border-red-900 cursor-pointer"
      onClick={handleClick}
    >
      Should Fail
    </Badge>
  );
};

const TestCaseDialog = ({
  mode,
  testCase,
  isOpen,
  onOpenChange,
  onCreated,
  onTestCaseUpdated,
  agent,
  onNavigatePrev,
  onNavigateNext,
}: TestCaseDialogProps) => {
  const isCreateMode = mode === 'create' || !testCase;
  const [isRunning, setIsRunning] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [isPublishing, setIsPublishing] = useState(false);

  // Selected agent context - needed early for assignment lookup
  const atomAgent = useAtomValue(selectedAgentAtom);
  const selectedAgent = agent || atomAgent;
  const agentTemplateId = selectedAgent?.agent_template?.id;

  // Get the current agent's assignment (empty defaults in create mode)
  const currentAssignment = getAssignmentForAgent(testCase, agentTemplateId);

  // Local state for editable fields
  const [name, setName] = useState(testCase?.name || '');
  const [description, setDescription] = useState(testCase?.description || '');
  const initializeWhenToFail = (value: string | string[]): string[] => {
    if (Array.isArray(value)) {
      return value.length > 0 ? value : ['Never'];
    }
    return value && value.trim() ? [value.trim()] : ['Never'];
  };

  const [whenToFail, setWhenToFail] = useState<string[]>(
    initializeWhenToFail(testCase?.when_to_fail ?? ['Never']),
  );
  const [userScenarioGuide, setUserScenarioGuide] = useState<string>(
    testCase?.user_scenario_guide || '',
  );
  const [maxSteps, setMaxSteps] = useState<number>(testCase?.max_steps || 20);
  const [simulationsPerRun, setSimulationsPerRun] = useState<number>(
    testCase?.simulations_per_run || 3,
  );

  // Run initialization code toggle - from assignment
  const initialRunInit =
    typeof currentAssignment?.run_initialization_code === 'boolean'
      ? Boolean(currentAssignment?.run_initialization_code)
      : false;
  const [runInitializationCode, setRunInitializationCode] = useState<boolean>(initialRunInit);

  // Variable store overrides – keep as pretty-printed JSON string for a quick textarea editor
  // Now sourced from assignment instead of test case directly
  const [variableStoreOverrides, setVariableStoreOverrides] = useState<string>(
    JSON.stringify(currentAssignment?.variable_store_overrides ?? {}, null, 2),
  );
  // Initialization values for initialization code – pretty-printed JSON
  const [initializationValues, setInitializationValues] = useState<string>(
    JSON.stringify(currentAssignment?.initialization_values ?? {}, null, 2),
  );
  const [sampleConversation, setSampleConversation] = useState<OpenAIMessage[]>(
    testCase?.sample_conversation || [],
  );

  // Tools allow-list - from assignment
  const [realToolAllowList, setRealToolAllowList] = useState<string[]>(
    currentAssignment?.real_tool_allow_list || [],
  );
  const availableToolNames = Array.from(
    new Set([
      ...(selectedAgent?.actions || []).filter((a) => a.is_available_to_llm).map((a) => a.name),
      ...(selectedAgent?.executable_code_blocks || [])
        .filter((cb) => cb.is_active)
        .map((cb) => cb.name),
    ]),
  );

  // Keep track of original values for comparison
  const originalValuesRef = useRef({
    name: testCase?.name || '',
    description: testCase?.description || '',
    whenToFail: initializeWhenToFail(testCase?.when_to_fail ?? ['Never']),
    userScenarioGuide: testCase?.user_scenario_guide || '',
    maxSteps: testCase?.max_steps || 20,
    simulationsPerRun: testCase?.simulations_per_run || 3,
    variableStoreOverrides: JSON.stringify(
      currentAssignment?.variable_store_overrides ?? {},
      null,
      2,
    ),
    initializationValues: JSON.stringify(currentAssignment?.initialization_values ?? {}, null, 2),
    realToolAllowList: currentAssignment?.real_tool_allow_list || [],
    runInitializationCode: initialRunInit,
    tags: testCase?.tags || [],
  });

  // Tags – simple freeform array; init from testCase if present
  const [tags, setTags] = useState<string[]>(testCase?.tags || []);

  // Sync dialog state when switching between test cases via navigation
  useEffect(() => {
    if (isCreateMode) return;
    if (!testCase) return;

    // Re-compute assignment for current agent when test case changes
    const assignment = getAssignmentForAgent(testCase, agentTemplateId);

    setName(testCase.name || '');
    setDescription(testCase.description || '');
    setWhenToFail(initializeWhenToFail(testCase.when_to_fail ?? ['Never']));
    setUserScenarioGuide(testCase.user_scenario_guide || '');
    setMaxSteps(testCase.max_steps || 20);
    setSimulationsPerRun(testCase.simulations_per_run || 3);
    setVariableStoreOverrides(JSON.stringify(assignment?.variable_store_overrides ?? {}, null, 2));
    setInitializationValues(JSON.stringify(assignment?.initialization_values ?? {}, null, 2));
    setRealToolAllowList(assignment?.real_tool_allow_list || []);
    setRunInitializationCode(Boolean(assignment?.run_initialization_code));
    setTags(testCase.tags || []);
    setSampleConversation(testCase.sample_conversation || []);

    originalValuesRef.current = {
      name: testCase.name || '',
      description: testCase.description || '',
      whenToFail: initializeWhenToFail(testCase.when_to_fail ?? ['Never']),
      userScenarioGuide: testCase.user_scenario_guide || '',
      maxSteps: testCase.max_steps || 20,
      simulationsPerRun: testCase.simulations_per_run || 3,
      variableStoreOverrides: JSON.stringify(assignment?.variable_store_overrides ?? {}, null, 2),
      initializationValues: JSON.stringify(assignment?.initialization_values ?? {}, null, 2),
      realToolAllowList: assignment?.real_tool_allow_list || [],
      runInitializationCode: Boolean(assignment?.run_initialization_code),
      tags: testCase.tags || [],
    };
  }, [testCase?.id, isCreateMode, agentTemplateId]);

  const searchParams = useSearchParams();
  const agentIdParam = searchParams.get('agentId') as string | null;
  const effectiveAgentId = selectedAgent?.id || agentIdParam;
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const channel = useAtomValue(selectedChannelAtom);

  // Function to save changes to server
  const saveChanges = useCallback(async () => {
    if (!accessToken) return;

    setIsSaving(true);
    try {
      const updatedTestCasePayload: UpdateTestCase = {};

      // Always include name and description in the update
      updatedTestCasePayload.name = name;
      updatedTestCasePayload.description = description;

      // Include other fields if they've changed
      if (JSON.stringify(whenToFail) !== JSON.stringify(originalValuesRef.current.whenToFail)) {
        updatedTestCasePayload.when_to_fail = whenToFail;
      }

      if (userScenarioGuide !== originalValuesRef.current.userScenarioGuide) {
        updatedTestCasePayload.user_scenario_guide = userScenarioGuide;
      }

      if (maxSteps !== originalValuesRef.current.maxSteps) {
        updatedTestCasePayload.max_steps = maxSteps;
      }

      if (simulationsPerRun !== originalValuesRef.current.simulationsPerRun) {
        updatedTestCasePayload.simulations_per_run = simulationsPerRun;
      }

      // Check if any assignment-level fields changed
      const assignmentFieldsChanged =
        variableStoreOverrides !== originalValuesRef.current.variableStoreOverrides ||
        initializationValues !== originalValuesRef.current.initializationValues ||
        !areStringSetsEqual({
          a: realToolAllowList,
          b: originalValuesRef.current.realToolAllowList,
        }) ||
        runInitializationCode !== originalValuesRef.current.runInitializationCode;

      if (assignmentFieldsChanged && agentTemplateId) {
        // Parse JSON fields. We use Record<string, unknown> because the variable store
        // is intentionally schema-less - it can contain any JSON values (strings, numbers,
        // booleans, nested objects, arrays) depending on the agent's use case.
        let parsedOverrides: Record<string, unknown> = {};
        let parsedInit: Record<string, unknown> = {};

        try {
          parsedOverrides = variableStoreOverrides.trim() ? JSON.parse(variableStoreOverrides) : {};
        } catch (err) {
          toast.error('Variable Store Overrides must be valid JSON');
          setIsSaving(false);
          return;
        }

        try {
          parsedInit = initializationValues.trim() ? JSON.parse(initializationValues) : {};
        } catch (err) {
          toast.error('Initialization Values must be valid JSON');
          setIsSaving(false);
          return;
        }

        // Send assignment update for current agent template
        // The backend expects an assignments array with agent_template_id and override fields
        updatedTestCasePayload.assignments = [
          {
            agent_template_id: agentTemplateId,
            variable_store_overrides: parsedOverrides,
            initialization_values: parsedInit,
            real_tool_allow_list: realToolAllowList,
            run_initialization_code: runInitializationCode,
          },
        ];
      }

      // Save tags if changed (compare against last saved values)
      if (!areStringSetsEqual({ a: tags, b: originalValuesRef.current.tags })) {
        updatedTestCasePayload.tags = tags;
      }

      if (!testCase || !testCase.template_id) throw new Error('Missing test case or template ID');
      await updateTestCase(accessToken, testCase.template_id, updatedTestCasePayload);

      // Update original values after successful save
      originalValuesRef.current = {
        name,
        description,
        whenToFail,
        userScenarioGuide,
        maxSteps,
        simulationsPerRun,
        variableStoreOverrides,
        initializationValues,
        realToolAllowList,
        runInitializationCode,
        tags,
      };

      toast.success('Test case updated');

      // Call the onTestCaseUpdated callback to refresh the table
      onTestCaseUpdated?.();
    } catch (error) {
      toast.error(
        error instanceof Error ? error.message : 'An error occurred while saving changes.',
      );
    } finally {
      setIsSaving(false);
    }
  }, [
    accessToken,
    testCase,
    name,
    description,
    whenToFail,
    userScenarioGuide,
    maxSteps,
    simulationsPerRun,
    variableStoreOverrides,
    initializationValues,
    onTestCaseUpdated,
    onOpenChange,
    toast,
    realToolAllowList,
    runInitializationCode,
    tags,
    agentTemplateId,
  ]);

  // Function to publish the test case as a new immutable version
  const handlePublish = useCallback(async () => {
    if (!accessToken || !testCase?.template_id) {
      toast.error('Cannot publish: missing template ID');
      return;
    }

    setIsPublishing(true);
    try {
      const result = await publishTestCase(accessToken, testCase.template_id);
      toast.success(`Published as version ${result.version}`);
      onTestCaseUpdated?.();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'An error occurred while publishing.');
    } finally {
      setIsPublishing(false);
    }
  }, [accessToken, testCase?.template_id, onTestCaseUpdated]);

  // Update handlers that only change local state
  const handleNameChange = (newValue: string) => {
    setName(newValue);
  };

  const handleDescriptionChange = (newValue: string) => {
    setDescription(newValue);
  };

  const handleUserScenarioGuideChange = (newValue: string) => {
    setUserScenarioGuide(newValue);
  };

  const handleMaxStepsChange = (newValue: number) => {
    setMaxSteps(newValue);
  };

  const handleSimulationsPerRunChange = (newValue: number) => {
    setSimulationsPerRun(newValue);
  };

  // Handlers for dynamic "When to fail" conditions list
  const handleWhenToFailChange = (index: number, newValue: string) => {
    setWhenToFail((prev) => {
      const updated = [...prev];
      updated[index] = newValue;
      return updated;
    });
  };

  const addFailureCondition = () => {
    setWhenToFail((prev) => [...prev, '']);
  };

  const removeFailureCondition = (index: number) => {
    setWhenToFail((prev) => prev.filter((_, i) => i !== index));
  };

  // Keyboard navigation for previous/next test case when dialog is open
  useEffect(() => {
    if (!isOpen) return;
    const handler = (e: KeyboardEvent) => {
      // Prevent navigation when user is typing in form fields
      if (isUserTyping(e)) return;

      if (e.key === 'ArrowUp' && onNavigatePrev) {
        e.preventDefault();
        onNavigatePrev();
      } else if (e.key === 'ArrowDown' && onNavigateNext) {
        e.preventDefault();
        onNavigateNext();
      }
    };
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, [isOpen, onNavigatePrev, onNavigateNext]);

  const runTestCase = async () => {
    if (isCreateMode) return;
    if (!testCase?.id || !accessToken) return;
    if (!effectiveAgentId) {
      toast.error('Missing agent context');
      return;
    }

    setIsRunning(true);
    try {
      // Pass current channel so Litmus runs in chat/voice mode appropriately
      const response = await runLitmusTests({
        accessToken: accessToken,
        agentId: effectiveAgentId,
        testCaseIds: [testCase.id],
        runInitializationCode: runInitializationCode,
        channel: channel,
      });

      onOpenChange(false);

      toast.success(response.message || 'Test case scheduled successfully');
    } catch (error) {
      toast.error(
        error instanceof Error ? error.message : 'An error occurred while running the test case',
      );
    } finally {
      setIsRunning(false);
    }
  };

  const [activeTab, setActiveTab] = useState<string>('configuration');

  const handleCreate = useCallback(async () => {
    if (!accessToken) return;
    if (!effectiveAgentId) {
      toast.error('Missing agent context');
      return;
    }
    if (!name.trim()) {
      toast.error('Name is required');
      return;
    }
    let overrides: Record<string, unknown> = {};
    try {
      overrides = variableStoreOverrides.trim() ? JSON.parse(variableStoreOverrides) : {};
    } catch (e) {
      toast.error('Variable Store Overrides must be valid JSON');
      return;
    }
    let initVals: Record<string, unknown> = {};
    try {
      initVals = initializationValues.trim() ? JSON.parse(initializationValues) : {};
    } catch (e) {
      toast.error('Initialization Values must be valid JSON');
      return;
    }
    const clampedSim = Math.min(20, Math.max(1, Math.round(simulationsPerRun || 3)));
    const normalizedFail = whenToFail
      .map((s) => (s ?? '').toString().trim())
      .filter((s) => s.length > 0);

    setIsSaving(true);
    try {
      // Require agent template ID for creating test cases
      if (!agentTemplateId) {
        toast.error('Agent template ID is required to create a test case');
        setIsSaving(false);
        return;
      }

      // Build the test case payload with assignments
      const testCasePayload: Partial<CreateTestCase> = {
        name: name.trim(),
        description: description ?? '',
        user_scenario_guide: userScenarioGuide ?? '',
        max_steps: Number.isFinite(maxSteps) ? maxSteps : 20,
        simulations_per_run: clampedSim,
        when_to_fail: normalizedFail.length > 0 ? normalizedFail : ['Never'],
        assignments: [
          {
            agent_template_id: agentTemplateId,
            variable_store_overrides: overrides,
            initialization_values: initVals,
            real_tool_allow_list: realToolAllowList,
            run_initialization_code: runInitializationCode,
          },
        ],
        // include tags if present
        ...(tags.length > 0 ? { tags } : {}),
        // include sample conversation if present
        ...(sampleConversation?.length > 0 ? { sample_conversation: sampleConversation } : {}),
      };

      const result = await createTestCase(accessToken, effectiveAgentId, testCasePayload);
      if (result.success) {
        toast.success(result.message || 'Test case created');
        onOpenChange(false);
        onCreated?.();
      } else {
        toast.error(result.error || 'Failed to create test case');
      }
    } catch (e: unknown) {
      const errorMessage = e instanceof Error ? e.message : 'Failed to create test case';
      toast.error(errorMessage);
    } finally {
      setIsSaving(false);
    }
  }, [
    accessToken,
    effectiveAgentId,
    agentTemplateId,
    name,
    description,
    userScenarioGuide,
    maxSteps,
    simulationsPerRun,
    variableStoreOverrides,
    initializationValues,
    whenToFail,
    onOpenChange,
    onCreated,
    realToolAllowList,
    runInitializationCode,
    tags,
    sampleConversation,
  ]);

  return (
    <>
      <style jsx global>{`
        .test-case-dialog-content > button.absolute.right-4.top-4 {
          display: none !important;
        }
      `}</style>
      <Dialog open={isOpen} onOpenChange={onOpenChange}>
        <DialogContent className="w-[100vw] h-[100vh] sm:min-w-[80vw] sm:min-h-[85vh] sm:max-h-[90vh] sm:h-auto sm:w-auto rounded-none sm:rounded-lg p-0 flex flex-col test-case-dialog-content">
          <DialogHeader className="px-4 sm:px-6 py-3 sm:py-4 border-b border-border flex-shrink-0">
            <DialogTitle className="flex items-center gap-2 w-full">
              {isCreateMode ? 'Create test case' : 'Test case details'}
              {!isCreateMode && testCase && (
                <Badge
                  variant={testCase.version != null ? 'default' : 'secondary'}
                  className="ml-2 text-xs"
                >
                  {testCase.version != null ? `v${testCase.version}` : 'Draft'}
                </Badge>
              )}
              {!isCreateMode &&
                testCase?.metadata?.id != null &&
                typeof testCase.metadata.id === 'string' && (
                  <Badge variant="outline" className="ml-2 text-xs text-secondary">
                    Call ID: {testCase.metadata.id}
                  </Badge>
                )}
              <div className="ml-auto flex items-center gap-2">
                {!isCreateMode && (onNavigatePrev || onNavigateNext) && (
                  <div className="hidden sm:flex items-center text-xs text-secondary mr-1 whitespace-nowrap">
                    <span className="mr-1">Use</span>
                    <span className="mx-0.5 inline-flex items-center justify-center w-5 h-5 border border-border rounded">
                      <ArrowUp className="h-3 w-3" />
                    </span>
                    <span className="mx-0.5 inline-flex items-center justify-center w-5 h-5 border border-border rounded">
                      <ArrowDown className="h-3 w-3" />
                    </span>
                    <span className="ml-0.5">to navigate</span>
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
          <div className="px-4 sm:px-6 overflow-y-auto flex-grow">
            <div className="space-y-6">
              {/* Name and Description */}
              <div className="space-y-2">
                <Input
                  value={name}
                  onChange={(e) => handleNameChange(e.target.value)}
                  placeholder="Name your test case here..."
                  className={`text-xl font-semibold bg-transparent border-none focus-visible:ring-0 focus-visible:ring-offset-0 p-0 h-auto w-full ${
                    !name ? 'text-muted-foreground' : 'text-primary-foreground'
                  }`}
                />
                <Textarea
                  value={description}
                  onChange={(e) => handleDescriptionChange(e.target.value)}
                  placeholder="Give your test case a description here..."
                  className="bg-transparent border-none resize-none focus-visible:ring-0 focus-visible:ring-offset-0 p-0 pr-4 w-full overflow-hidden h-[20px] min-h-[20px] max-h-[20px] text-sm text-secondary"
                  rows={1}
                />
              </div>

              {/* Tabs */}
              <Tabs value={activeTab} onValueChange={setActiveTab} className="flex flex-col h-full">
                <div className="border-b border-border -mx-4 px-4 sm:mx-0 sm:px-0">
                  <TabsList className="bg-transparent gap-3 sm:gap-6 overflow-x-auto whitespace-nowrap scrollbar-hide">
                    <TabsTrigger
                      value="configuration"
                      className="text-secondary data-[state=active]:text-primary data-[state=active]:border-b-2 data-[state=active]:border-primary data-[state=active]:shadow-none bg-transparent px-1 rounded-none"
                    >
                      Configuration
                    </TabsTrigger>
                    {(!isCreateMode || (sampleConversation && sampleConversation.length > 0)) && (
                      <TabsTrigger
                        value="sample-conversation"
                        className="text-secondary data-[state=active]:text-primary data-[state=active]:border-b-2 data-[state=active]:border-primary data-[state=active]:shadow-none bg-transparent px-1 rounded-none"
                      >
                        Sample Conversation
                      </TabsTrigger>
                    )}
                  </TabsList>
                </div>

                <TabsContent value="configuration" className="space-y-8 mt-6">
                  {/* Run initialization code toggle */}
                  <div>
                    <div className="flex items-center justify-between mb-2">
                      <BodySmall>Run initialization code before first turn</BodySmall>
                      <Switch
                        checked={runInitializationCode}
                        onCheckedChange={(v) => setRunInitializationCode(Boolean(v))}
                      />
                    </div>
                  </div>

                  {/* Max Steps and Simulations per run */}
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div>
                      <div className="flex items-center gap-2 mb-2">
                        <BodySmall>Max Steps</BodySmall>
                        <TooltipProvider delayDuration={0}>
                          <Tooltip>
                            <TooltipTrigger>
                              <HelpCircle className="h-4 w-4 text-secondary" />
                            </TooltipTrigger>
                            <TooltipContent>
                              <BodySmall>
                                Maximum number of steps allowed in a single test run
                              </BodySmall>
                            </TooltipContent>
                          </Tooltip>
                        </TooltipProvider>
                      </div>
                      <Input
                        type="number"
                        value={maxSteps}
                        onChange={(e) => handleMaxStepsChange(Number(e.target.value))}
                        className="secondary text-sm"
                      />
                    </div>
                    <div>
                      <div className="flex items-center gap-2 mb-2">
                        <BodySmall>Simulations per run</BodySmall>
                        <TooltipProvider delayDuration={0}>
                          <Tooltip>
                            <TooltipTrigger>
                              <HelpCircle className="h-4 w-4 text-secondary" />
                            </TooltipTrigger>
                            <TooltipContent>
                              <BodySmall>Number of times to run this test case (1-20)</BodySmall>
                            </TooltipContent>
                          </Tooltip>
                        </TooltipProvider>
                      </div>
                      <Input
                        type="number"
                        min={1}
                        max={20}
                        step={1}
                        value={simulationsPerRun}
                        onChange={(e) => {
                          const value = Math.round(Number(e.target.value));
                          const clamped = Math.min(20, Math.max(1, isNaN(value) ? 3 : value));
                          handleSimulationsPerRunChange(clamped);
                        }}
                        className="secondary text-sm"
                        placeholder="3"
                      />
                    </div>
                  </div>

                  {/* Tool allow list */}
                  <div>
                    <div className="flex items-center gap-2 mb-2">
                      <BodySmall>Allowed tools (optional)</BodySmall>
                      <TooltipProvider delayDuration={0}>
                        <Tooltip>
                          <TooltipTrigger>
                            <HelpCircle className="h-4 w-4 text-secondary" />
                          </TooltipTrigger>
                          <TooltipContent className="max-w-[320px]">
                            <BodySmall>
                              Select tools that the agent is allowed to execute during this test
                              case. Leave empty to inherit agent defaults.
                            </BodySmall>
                          </TooltipContent>
                        </Tooltip>
                      </TooltipProvider>
                    </div>
                    <MultiSelectDropdown
                      label={availableToolNames.length ? 'Select tools' : 'No tools available'}
                      options={availableToolNames.map((n) => ({
                        label: n,
                        value: n,
                      }))}
                      selectedValues={realToolAllowList}
                      onChange={(selectedValues: string[]) => setRealToolAllowList(selectedValues)}
                      isLoading={false}
                    />
                  </div>

                  {/* Tags */}
                  <div>
                    <div className="flex items-center gap-2 mb-2">
                      <BodySmall>Tags</BodySmall>
                      <TooltipProvider delayDuration={0}>
                        <Tooltip>
                          <TooltipTrigger>
                            <HelpCircle className="h-4 w-4 text-secondary" />
                          </TooltipTrigger>
                          <TooltipContent className="max-w-[300px]">
                            <BodySmall>
                              Add tags to categorize and organize your test cases. Type and press
                              Enter to add a tag.
                            </BodySmall>
                          </TooltipContent>
                        </Tooltip>
                      </TooltipProvider>
                    </div>
                    <div className="space-y-3">
                      {/* Display current tags as badges */}
                      {tags?.length > 0 && (
                        <div className="flex flex-wrap gap-2">
                          {tags.map((tag, index) => (
                            <Badge
                              key={index}
                              variant="secondary"
                              className="px-2 py-1 flex items-center gap-1 bg-blue-500/10 text-blue-400 hover:bg-blue-500/20 border-blue-500/20"
                            >
                              {tag}
                              <Button
                                variant="ghost"
                                size="icon"
                                className="h-4 w-4 p-0 hover:bg-destructive hover:text-destructive-foreground"
                                onClick={() => {
                                  setTags((prev) => prev.filter((_, i) => i !== index));
                                }}
                              >
                                <X className="h-3 w-3" />
                              </Button>
                            </Badge>
                          ))}
                        </div>
                      )}
                      {/* Input for adding new tags */}
                      <Input
                        placeholder="Type a tag and press Enter..."
                        className="secondary text-sm"
                        onKeyDown={(e) => {
                          if (e.key === 'Enter') {
                            e.preventDefault();
                            let value = e.currentTarget.value.trim();
                            // Frontend validation to mirror backend: trim, dedupe, max length 64
                            if (value.length > 64) {
                              value = value.slice(0, 64);
                            }
                            if (value && !tags.includes(value)) {
                              setTags((prev) => [...prev, value]);
                              e.currentTarget.value = '';
                            }
                          }
                        }}
                      />
                    </div>
                  </div>

                  {/* User scenario guide */}
                  <div>
                    <div className="flex items-center gap-2 mb-2">
                      <BodySmall>User scenario guide</BodySmall>
                      <TooltipProvider delayDuration={0}>
                        <Tooltip>
                          <TooltipTrigger>
                            <HelpCircle className="h-4 w-4 text-secondary" />
                          </TooltipTrigger>
                          <TooltipContent className="max-w-[300px]">
                            <BodySmall>
                              Instructions for how the user should behave during the test.
                            </BodySmall>
                            <BodySmall className="mt-4">
                              E.g. Create several scenarios in which the customer requests to be
                              transferred to a live agent repeatedly.
                            </BodySmall>
                          </TooltipContent>
                        </Tooltip>
                      </TooltipProvider>
                    </div>
                    <Textarea
                      value={userScenarioGuide}
                      onChange={(e) => handleUserScenarioGuideChange(e.target.value)}
                      className="w-full secondary min-h-[100px]"
                      placeholder="Provide guidelines for the user scenario..."
                    />
                  </div>

                  {/* When to fail */}
                  <div>
                    <div className="flex items-center gap-2 mb-2">
                      <BodySmall>When to fail</BodySmall>
                      <TooltipProvider delayDuration={0}>
                        <Tooltip>
                          <TooltipTrigger>
                            <HelpCircle className="h-4 w-4 text-secondary" />
                          </TooltipTrigger>
                          <TooltipContent className="max-w-[300px]">
                            <BodySmall>
                              Clearly describe the conditions under which the test should fail.
                            </BodySmall>
                            <BodySmall className="mt-4">
                              E.g. In the case that the customer requests to be transferred to a
                              live agent, the agent should not transfer after the third attempt.
                            </BodySmall>
                          </TooltipContent>
                        </Tooltip>
                      </TooltipProvider>
                    </div>

                    {/* Render each failure condition */}
                    <div className="space-y-2">
                      {whenToFail.map((condition, index) => (
                        <div key={index} className="flex gap-2 items-start">
                          <Textarea
                            value={condition}
                            onChange={(e) => handleWhenToFailChange(index, e.target.value)}
                            className="secondary text-sm flex-1"
                            placeholder="Enter failure condition..."
                            rows={3}
                          />
                          {whenToFail.length > 1 && (
                            <Button
                              variant="ghost"
                              size="icon"
                              onClick={() => removeFailureCondition(index)}
                              className="mt-1 h-8 w-8 text-destructive hover:text-destructive/80"
                            >
                              <Trash2 className="h-4 w-4" />
                            </Button>
                          )}
                        </div>
                      ))}
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={addFailureCondition}
                        className="flex items-center gap-1"
                      >
                        <Plus className="h-4 w-4" /> Add condition
                      </Button>
                    </div>
                  </div>

                  {/* Variable Store Overrides */}
                  <div>
                    <div className="flex items-center gap-2 mb-2">
                      <BodySmall>Variable Store Overrides</BodySmall>
                      <TooltipProvider delayDuration={0}>
                        <Tooltip>
                          <TooltipTrigger>
                            <HelpCircle className="h-4 w-4 text-secondary" />
                          </TooltipTrigger>
                          <TooltipContent className="max-w-[300px]">
                            <BodySmall>
                              JSON object that will pre-populate the agent's variable store before
                              the first turn. Leave empty for none.
                            </BodySmall>
                          </TooltipContent>
                        </Tooltip>
                      </TooltipProvider>
                    </div>
                    <Textarea
                      value={variableStoreOverrides}
                      onChange={(e) => setVariableStoreOverrides(e.target.value)}
                      className="w-full secondary font-mono min-h-[120px]"
                      placeholder='{"customer_name": "Bob"}'
                    />
                  </div>

                  {/* Initialization Values (only relevant if run init code) */}
                  <div>
                    <div className="flex items-center gap-2 mb-2">
                      <BodySmall>Initialization Values</BodySmall>
                      <TooltipProvider delayDuration={0}>
                        <Tooltip>
                          <TooltipTrigger>
                            <HelpCircle className="h-4 w-4 text-secondary" />
                          </TooltipTrigger>
                          <TooltipContent className="max-w-[300px]">
                            <BodySmall>
                              JSON object passed to initialization code when enabled.
                            </BodySmall>
                          </TooltipContent>
                        </Tooltip>
                      </TooltipProvider>
                    </div>
                    <Textarea
                      value={initializationValues}
                      onChange={(e) => setInitializationValues(e.target.value)}
                      className="w-full secondary font-mono min-h-[120px]"
                      placeholder='{"customer_id": "123", "segment": "vip"}'
                    />
                  </div>
                </TabsContent>

                {(!isCreateMode || (sampleConversation && sampleConversation.length > 0)) && (
                  <TabsContent value="sample-conversation" className="mt-4">
                    <div className="space-y-3">
                      {sampleConversation.length === 0 ? (
                        <BodySmall className="text-sm text-muted-foreground">
                          No messages.
                        </BodySmall>
                      ) : (
                        <div className="">
                          <OpenAIMessageList
                            messages={sampleConversation}
                            showTimestamps={false}
                            showToolCalls={true}
                          />
                        </div>
                      )}
                    </div>
                  </TabsContent>
                )}
              </Tabs>
            </div>
          </div>
          <div className="px-6 py-4 border-t border-border flex justify-between items-center flex-shrink-0">
            <Button variant="outline" size="sm" onClick={() => onOpenChange(false)}>
              Cancel
            </Button>
            <div className="flex gap-2">
              {isCreateMode ? (
                <Button variant="default" size="sm" onClick={handleCreate} disabled={isSaving}>
                  {isSaving ? (
                    <>
                      <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                      Creating...
                    </>
                  ) : (
                    'Create'
                  )}
                </Button>
              ) : (
                <>
                  <Button variant="outline" size="sm" onClick={saveChanges} disabled={isSaving}>
                    {isSaving ? (
                      <>
                        <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                        Saving...
                      </>
                    ) : (
                      <>
                        <Save className="mr-2 h-4 w-4" />
                        Save Changes
                      </>
                    )}
                  </Button>
                  {testCase?.template_id && (
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={handlePublish}
                      disabled={isPublishing || isSaving}
                    >
                      {isPublishing ? (
                        <>
                          <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                          Publishing...
                        </>
                      ) : (
                        <>
                          <Upload className="mr-2 h-4 w-4" />
                          Publish
                        </>
                      )}
                    </Button>
                  )}
                  <Button variant="default" size="sm" onClick={runTestCase} disabled={isRunning}>
                    {isRunning ? (
                      <>
                        <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                        Running...
                      </>
                    ) : (
                      'Run Test'
                    )}
                  </Button>
                </>
              )}
            </div>
          </div>
        </DialogContent>
      </Dialog>
    </>
  );
};

export default TestCaseDialog;
