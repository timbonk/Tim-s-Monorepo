'use client';

import { Textarea } from '@/components/ui/textarea';
import { cn } from '@/lib/utils';
import { useEffect, useMemo, useState } from 'react';
import { selectedAgentAtom } from '@/jotai/agents';
import { useAtom } from 'jotai';
import { Heading5 } from '@/components/typography/brand';
import { TextContainer } from '@/components/containers/TextContainer';
import { APP_ROUTES } from '@/app/routes';
import { Button } from '@/components/ui/button';
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover';
import { Label } from '@/components/ui/label';
import {
  ClassifierModelOptionsList,
  DEFAULT_CLASSIFIER_BACKUP_MODEL,
  DEFAULT_CLASSIFIER_HEDGING_DELAY_MS,
  DEFAULT_CLASSIFIER_PRIMARY_MODEL,
} from '@/lists/agents/classifierModelOptions';

import {
  Agent,
  LLMOptions,
  ModelConfig,
  SystemPromptConfig,
  ReasoningEffort,
  Verbosity,
  REASONING_EFFORT_OPTIONS,
  VERBOSITY_OPTIONS,
  isReasoningModel,
  isVerbosityModel,
  getDefaultVerbosity,
} from '@/app/(dashboard)/agents/types';
import { ChevronsUpDown, Copy } from 'lucide-react';
import { useRouter } from 'next/navigation';
import { toast } from 'sonner';
import { encode } from 'gpt-tokenizer';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { LLMOptionsList } from '@/lists/agents/llmOptionsList';
import { SwitchText } from '@/components/ui/switch-text';
import { SectionalPromptsDisplay } from './sectional-prompts-display';

const MAX_CHARS = 90000;

const buildDefaultSystemPromptConfig = (agent: Agent | null): SystemPromptConfig => ({
  enabled: false,
  base_prompt: agent?.system_prompt || '',
  always_on_tools: [],
  scenarios: [],
  classifier_primary_model: DEFAULT_CLASSIFIER_PRIMARY_MODEL,
  classifier_backup_model: DEFAULT_CLASSIFIER_BACKUP_MODEL,
  enable_classifier_hedging: true,
  classifier_hedging_delay_ms: DEFAULT_CLASSIFIER_HEDGING_DELAY_MS,
});

// Helper to get model value from llm_model (supports both formats)
const getModelValue = (llm_model: ModelConfig | LLMOptions | undefined): LLMOptions => {
  if (!llm_model) return LLMOptions.GPT_4O;
  if (typeof llm_model === 'object' && 'model' in llm_model) {
    return llm_model.model;
  }
  return llm_model as LLMOptions;
};

export const SystemPrompt = () => {
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const [showLimit, setShowLimit] = useState(false);
  const [selectedModel, setSelectedModel] = useState(
    () => getModelValue(selectedAgent?.llm_model) || LLMOptions.GPT_4O,
  );
  const [isClassifierPopoverOpen, setIsClassifierPopoverOpen] = useState(false);

  const router = useRouter();

  // Calculate token count
  const tokenCount = useMemo(() => {
    if (!selectedAgent?.system_prompt) return 0;
    return encode(selectedAgent?.system_prompt).length;
  }, [selectedAgent?.system_prompt]);

  // Get token count color
  const getTokenCountColor = useMemo(() => {
    if (tokenCount < 2000) return 'text-green-500';
    if (tokenCount <= 8000) return 'text-yellow-500';
    return 'text-red-500';
  }, [tokenCount]);

  // Calculate character count
  const charCount = useMemo(() => {
    return selectedAgent?.system_prompt?.length || 0;
  }, [selectedAgent?.system_prompt]);

  const updateSystemPromptConfig = (
    updater: (cfg: SystemPromptConfig, agent: Agent) => SystemPromptConfig,
  ) => {
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      // Start with defaults, then overlay existing config (to fill in nulls)
      const defaults = buildDefaultSystemPromptConfig(prevState);
      const existingCfg = prevState.system_prompt_config;
      const prevCfg: SystemPromptConfig = {
        ...defaults,
        ...existingCfg,
        // Ensure null classifier fields get replaced with defaults
        classifier_primary_model:
          existingCfg?.classifier_primary_model ?? defaults.classifier_primary_model,
        classifier_backup_model:
          existingCfg?.classifier_backup_model ?? defaults.classifier_backup_model,
      };
      return {
        ...prevState,
        system_prompt_config: updater(prevCfg, prevState),
      };
    });
  };

  // Build options with "Default: " prefix for default models
  const getPrimaryClassifierOptions = useMemo(() => {
    return ClassifierModelOptionsList.map((option) => ({
      value: option.value,
      label:
        option.value === DEFAULT_CLASSIFIER_PRIMARY_MODEL
          ? `Default: ${option.label}`
          : option.label,
    }));
  }, []);

  const getBackupClassifierOptions = useMemo(() => {
    return ClassifierModelOptionsList.map((option) => ({
      value: option.value,
      label:
        option.value === DEFAULT_CLASSIFIER_BACKUP_MODEL
          ? `Default: ${option.label}`
          : option.label,
    }));
  }, []);

  const handleClassifierModelChange = (
    field: 'classifier_primary_model' | 'classifier_backup_model',
    value: string,
  ) => {
    updateSystemPromptConfig((cfg) => ({
      ...cfg,
      [field]: value,
    }));
  };

  const displaySpcConfig = useMemo<SystemPromptConfig>(() => {
    const baseCfg =
      selectedAgent?.system_prompt_config ?? buildDefaultSystemPromptConfig(selectedAgent);
    const localScenarios = Array.isArray(baseCfg.scenarios) ? baseCfg.scenarios : [];
    const sharedScenarios = Array.isArray(selectedAgent?.shared_spc_scenarios_preview)
      ? (selectedAgent!.shared_spc_scenarios_preview as SystemPromptConfig['scenarios']) // display-only
      : [];
    const nameSet = new Set(localScenarios.map((s) => (s?.name || '').toLowerCase()));
    const merged = [
      ...localScenarios,
      ...sharedScenarios.filter((s) => !nameSet.has((s?.name || '').toLowerCase())),
    ];
    return { ...baseCfg, scenarios: merged };
  }, [
    selectedAgent?.system_prompt_config,
    selectedAgent?.system_prompt,
    selectedAgent?.shared_spc_scenarios_preview,
  ]);

  // Use stored value or fall back to default if null/undefined
  const primarySelectValue =
    selectedAgent?.system_prompt_config?.classifier_primary_model ||
    DEFAULT_CLASSIFIER_PRIMARY_MODEL;
  const backupSelectValue =
    selectedAgent?.system_prompt_config?.classifier_backup_model || DEFAULT_CLASSIFIER_BACKUP_MODEL;

  const isDpiEnabled = !!selectedAgent?.system_prompt_config?.enabled;

  useEffect(() => {
    if (!isDpiEnabled) {
      setIsClassifierPopoverOpen(false);
    }
  }, [isDpiEnabled]);

  // Get current model config
  const currentModelConfig = useMemo(() => {
    if (!selectedAgent?.llm_model) {
      return { model: LLMOptions.GPT_4O, reasoning_effort: null, verbosity: null };
    }
    if (typeof selectedAgent.llm_model === 'object' && 'model' in selectedAgent.llm_model) {
      return selectedAgent.llm_model;
    }
    return {
      model: getModelValue(selectedAgent.llm_model),
      reasoning_effort: null,
      verbosity: null,
    };
  }, [selectedAgent?.llm_model]);

  const currentReasoningEffort = currentModelConfig.reasoning_effort ?? null;
  const currentVerbosity = currentModelConfig.verbosity ?? null;
  const showReasoningEffort = isReasoningModel(selectedModel);
  const showVerbosity = isVerbosityModel(selectedModel);
  const defaultVerbosity = getDefaultVerbosity(selectedAgent?.agent_type);

  if (!selectedAgent) {
    router.push(APP_ROUTES.AGENTS.ROOT);
    return null;
  }

  const handleChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    const newValue = e.target.value;
    if (newValue.length <= MAX_CHARS) {
      setSelectedAgent((prevState) => {
        if (!prevState) return prevState;
        return {
          ...prevState,
          system_prompt: newValue,
        };
      });
    }

    // Show limit when user is above 50x000 characters
    setShowLimit(newValue.length > 50000);
  };

  // Handle model change
  const handleModelChange = (value: string) => {
    const newModel = value as LLMOptions;
    setSelectedModel(newModel);
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;

      const agentDefaultVerbosity = getDefaultVerbosity(prevState.agent_type);
      // Preserve existing settings if the new model also supports them
      // Use agent-type-based default for verbosity when switching to a model that supports it
      const newModelConfig: ModelConfig = {
        model: newModel,
        reasoning_effort: isReasoningModel(newModel)
          ? (currentModelConfig.reasoning_effort ?? null)
          : null,
        verbosity: isVerbosityModel(newModel)
          ? (currentModelConfig.verbosity ?? agentDefaultVerbosity)
          : null,
      };

      return {
        ...prevState,
        llm_model: newModelConfig,
      };
    });
  };

  // Handle reasoning effort change
  const handleReasoningEffortChange = (value: string) => {
    setSelectedAgent((prevState) => {
      if (!prevState || !selectedModel) return prevState;

      const newModelConfig: ModelConfig = {
        model: selectedModel,
        reasoning_effort: value as ReasoningEffort,
        verbosity: currentModelConfig.verbosity ?? null,
      };

      return {
        ...prevState,
        llm_model: newModelConfig,
      };
    });
  };

  // Handle verbosity change
  const handleVerbosityChange = (value: string) => {
    setSelectedAgent((prevState) => {
      if (!prevState || !selectedModel) return prevState;

      const newModelConfig: ModelConfig = {
        model: selectedModel,
        reasoning_effort: currentModelConfig.reasoning_effort ?? null,
        verbosity: value as Verbosity,
      };

      return {
        ...prevState,
        llm_model: newModelConfig,
      };
    });
  };

  const remainingChars = MAX_CHARS - (selectedAgent?.system_prompt?.length || 0);
  const isNearLimit = remainingChars < 3000;
  const isAtLimit = remainingChars === 0;

  return (
    <div className="flex flex-col h-full w-full gap-4">
      <TextContainer variant="heading-5">
        <div className="flex flex-col gap-3 mb-2 md:flex-row md:items-center md:justify-between">
          <Heading5>System prompt</Heading5>
          <div className="flex flex-wrap items-center gap-4 md:justify-end">
            <div className="flex items-center gap-2 shrink-0">
              <SwitchText
                checked={isDpiEnabled}
                onCheckedChange={(checked) => {
                  updateSystemPromptConfig((cfg) => ({
                    ...cfg,
                    enabled: checked,
                  }));
                }}
                label="Dynamic Prompt Injection"
                disabled={!selectedAgent?.is_draft}
              />
            </div>
            <Popover
              open={isDpiEnabled ? isClassifierPopoverOpen : false}
              onOpenChange={(open) => {
                if (!isDpiEnabled) {
                  setIsClassifierPopoverOpen(false);
                  return;
                }
                setIsClassifierPopoverOpen(open);
              }}
            >
              <PopoverTrigger asChild>
                <Button
                  variant="outline"
                  size="sm"
                  className="h-7 w-36 justify-between px-3 text-xs font-normal"
                  disabled={!isDpiEnabled}
                  title={
                    isDpiEnabled
                      ? 'View scenario classifier models'
                      : 'Enable DPI to view classifier models'
                  }
                >
                  <span className="truncate">Scenario Classifier</span>
                  <ChevronsUpDown className="ml-2 h-3 w-3 shrink-0 text-muted-foreground opacity-50" />
                </Button>
              </PopoverTrigger>
              <PopoverContent
                align="start"
                className="w-80 space-y-4 p-4 bg-background/95 backdrop-blur-md border-border/40 shadow-xl"
              >
                <div className="space-y-2">
                  <Label className="text-xs font-medium text-muted-foreground">
                    Primary classifier
                  </Label>
                  <Select
                    value={primarySelectValue}
                    onValueChange={(value) =>
                      handleClassifierModelChange('classifier_primary_model', value)
                    }
                    disabled={!selectedAgent?.is_draft}
                  >
                    <SelectTrigger className="h-8 text-xs">
                      <SelectValue placeholder="Select primary model" />
                    </SelectTrigger>
                    <SelectContent>
                      {getPrimaryClassifierOptions.map((option) => (
                        <SelectItem key={`primary-${option.value}`} value={option.value}>
                          {option.label}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-2">
                  <Label className="text-xs font-medium text-muted-foreground">
                    Backup classifier
                  </Label>
                  <Select
                    value={backupSelectValue}
                    onValueChange={(value) =>
                      handleClassifierModelChange('classifier_backup_model', value)
                    }
                    disabled={!selectedAgent?.is_draft}
                  >
                    <SelectTrigger className="h-8 text-xs">
                      <SelectValue placeholder="Select backup model" />
                    </SelectTrigger>
                    <SelectContent>
                      {getBackupClassifierOptions.map((option) => (
                        <SelectItem key={`backup-${option.value}`} value={option.value}>
                          {option.label}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
              </PopoverContent>
            </Popover>
            <Select
              value={selectedModel}
              onValueChange={handleModelChange}
              disabled={!selectedAgent?.is_draft}
            >
              <SelectTrigger className="w-36 h-7 text-xs">
                <SelectValue placeholder="Select model" />
              </SelectTrigger>
              <SelectContent>
                {LLMOptionsList.map((option) => (
                  <SelectItem key={option.value} value={option.value}>
                    {option.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            {showReasoningEffort && (
              <div className="flex items-center gap-2">
                <span className="text-xs text-gray-400 whitespace-nowrap">Reasoning effort</span>
                <Select
                  value={currentReasoningEffort ?? ReasoningEffort.NONE}
                  onValueChange={handleReasoningEffortChange}
                  disabled={!selectedAgent?.is_draft}
                >
                  <SelectTrigger className="w-36 h-7 text-xs">
                    <SelectValue placeholder="Select effort" />
                  </SelectTrigger>
                  <SelectContent>
                    {REASONING_EFFORT_OPTIONS.map((option) => (
                      <SelectItem key={option.value} value={option.value}>
                        {option.label}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            )}
            {showVerbosity && (
              <div className="flex items-center gap-2">
                <span className="text-xs text-gray-400 whitespace-nowrap">Verbosity</span>
                <Select
                  value={currentVerbosity ?? defaultVerbosity}
                  onValueChange={handleVerbosityChange}
                  disabled={!selectedAgent?.is_draft}
                >
                  <SelectTrigger className="w-36 h-7 text-xs">
                    <SelectValue placeholder="Select verbosity" />
                  </SelectTrigger>
                  <SelectContent>
                    {VERBOSITY_OPTIONS.map((option) => (
                      <SelectItem key={option.value} value={option.value}>
                        {option.label}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            )}
            <div className="flex items-center text-xs space-x-4">
              <span className="text-gray-400">{charCount.toLocaleString()} characters</span>
              <span className={getTokenCountColor}>{tokenCount.toLocaleString()} tokens</span>
            </div>
          </div>
        </div>
        {selectedAgent?.system_prompt_config?.enabled ? (
          <SectionalPromptsDisplay config={displaySpcConfig} />
        ) : (
          <>
            <Textarea
              className={cn(
                'min-h-[calc(100vh-330px)] resize-none outline-none ',
                isAtLimit &&
                  'border-red-500/50 focus:border-red-500/50 focus:ring-red-500/20 max-w-md ',
              )}
              value={selectedAgent?.system_prompt || ''}
              onChange={handleChange}
              placeholder="Example: You are a helpful AI assistant focused on providing clear and accurate information. 
                    You should maintain a professional yet friendly tone..."
              maxLength={MAX_CHARS}
            />
            {showLimit && (
              <div
                className={cn(
                  'absolute bottom-3 right-3 text-xs',
                  isNearLimit ? 'text-brand-400' : isAtLimit ? 'text-red-400' : 'text-neutral-500',
                )}
              >
                {remainingChars.toLocaleString()} characters remaining
              </div>
            )}
          </>
        )}
      </TextContainer>

      {selectedAgent?.last_prompt_build_log_id && selectedAgent.last_prompt_build_log_id !== '' && (
        <div className="flex items-center gap-2 text-xs w-fit">
          <span className="text-gray-400">Build Log ID</span>
          <span className="text-gray-400 font-mono">{selectedAgent.last_prompt_build_log_id}</span>
          <Button
            variant="ghost"
            size="icon"
            onClick={() => {
              navigator.clipboard.writeText(selectedAgent.last_prompt_build_log_id || '');
              toast.success('Build Log ID copied to clipboard');
            }}
            className="h-6 w-6"
            title="Copy to clipboard"
          >
            <Copy className="h-3 w-3" />
          </Button>
        </div>
      )}
    </div>
  );
};
