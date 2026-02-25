import {
  LLMOptions,
  ModelConfig,
  ReasoningEffort,
  Verbosity,
  REASONING_EFFORT_OPTIONS,
  VERBOSITY_OPTIONS,
  isReasoningModel,
  isVerbosityModel,
  getDefaultVerbosity,
} from '@/app/(dashboard)/agents/types';
import { Label } from '@/components/ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { selectedAgentAtom } from '@/jotai/agents';
import { LLMOptionsList } from '@/lists/agents/llmOptionsList';
import { normalizeModelConfig } from '@/app/(dashboard)/agents/utils';
import { useAtom } from 'jotai';

/**
 * Helper to get the model value from llm_model (supports both formats).
 */
const getModelValue = (llm_model: ModelConfig | LLMOptions | undefined): LLMOptions | undefined => {
  if (!llm_model) return undefined;
  if (typeof llm_model === 'object' && 'model' in llm_model) {
    return llm_model.model;
  }
  return llm_model as LLMOptions;
};

export const LLMModelSelector = () => {
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);

  const modelConfig = normalizeModelConfig(selectedAgent?.llm_model);
  const currentModel = getModelValue(selectedAgent?.llm_model);
  const currentReasoningEffort = modelConfig?.reasoning_effort ?? null;
  const currentVerbosity = modelConfig?.verbosity ?? null;
  const showReasoningEffort = currentModel ? isReasoningModel(currentModel) : false;
  const showVerbosity = currentModel ? isVerbosityModel(currentModel) : false;
  const defaultVerbosity = getDefaultVerbosity(selectedAgent?.agent_type);

  const handleModelChange = (value: LLMOptions) => {
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;

      const agentDefaultVerbosity = getDefaultVerbosity(prevState.agent_type);
      // Preserve existing settings if the new model also supports them
      // Use agent-type-based default for verbosity when switching to a model that supports it
      const newModelConfig: ModelConfig = {
        model: value,
        reasoning_effort: isReasoningModel(value) ? (modelConfig?.reasoning_effort ?? null) : null,
        verbosity: isVerbosityModel(value)
          ? (modelConfig?.verbosity ?? agentDefaultVerbosity)
          : null,
      };

      return {
        ...prevState,
        llm_model: newModelConfig,
      };
    });
  };

  const handleReasoningEffortChange = (value: string) => {
    setSelectedAgent((prevState) => {
      if (!prevState || !currentModel) return prevState;

      const newModelConfig: ModelConfig = {
        model: currentModel,
        reasoning_effort: value as ReasoningEffort,
        verbosity: modelConfig?.verbosity ?? null,
      };

      return {
        ...prevState,
        llm_model: newModelConfig,
      };
    });
  };

  const handleVerbosityChange = (value: string) => {
    setSelectedAgent((prevState) => {
      if (!prevState || !currentModel) return prevState;

      const newModelConfig: ModelConfig = {
        model: currentModel,
        reasoning_effort: modelConfig?.reasoning_effort ?? null,
        verbosity: value as Verbosity,
      };

      return {
        ...prevState,
        llm_model: newModelConfig,
      };
    });
  };

  return (
    <div className="space-y-4">
      <div className="space-y-2">
        <Label>Language Model</Label>
        <Select value={currentModel} onValueChange={handleModelChange}>
          <SelectTrigger className="w-full">
            <SelectValue placeholder="Select a language model" />
          </SelectTrigger>
          <SelectContent>
            {LLMOptionsList.map((option) => (
              <SelectItem key={option.value} value={option.value}>
                {option.label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      {showReasoningEffort && (
        <div className="space-y-2">
          <Label>Reasoning Effort (Optional)</Label>
          <Select
            value={currentReasoningEffort ?? ReasoningEffort.NONE}
            onValueChange={handleReasoningEffortChange}
          >
            <SelectTrigger className="w-full">
              <SelectValue placeholder="Select reasoning effort" />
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
        <div className="space-y-2">
          <Label>Verbosity (Optional)</Label>
          <Select
            value={currentVerbosity ?? defaultVerbosity}
            onValueChange={handleVerbosityChange}
          >
            <SelectTrigger className="w-full">
              <SelectValue placeholder="Select verbosity level" />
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
    </div>
  );
};
