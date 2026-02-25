'use client';

import { TextContainer } from '@/components/containers/TextContainer';
import CodeEditor from '../../common/code-editor';
import { Button } from '@/components/ui/button';
import { selectedAgentAtom } from '@/jotai/agents';
import { useAtom } from 'jotai';
import { useState } from 'react';
import { Heading5 } from '@/components/typography/brand';
import { useIsAgentLocked } from '@/app/(dashboard)/agents/hooks/useIsAgentLocked';

const Reasoning = () => {
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const isAgentDisabled = useIsAgentLocked(selectedAgent);

  const [reasoningSchemaValue, setReasoningSchemaValue] = useState(
    JSON.stringify(selectedAgent?.llm_reasoning_schema ?? null, null, 2),
  );
  const [outputSchemaValue, setOutputSchemaValue] = useState(
    JSON.stringify(selectedAgent?.output_schema ?? null, null, 2),
  );
  const [reasoningSchemaError, setReasoningSchemaError] = useState<string>();
  const [outputSchemaError, setOutputSchemaError] = useState<string>();

  const handleReasoningSchemaChange = (value: string) => {
    setReasoningSchemaValue(value);
  };

  const handleOutputSchemaChange = (value: string) => {
    setOutputSchemaValue(value);
  };

  const handleFormatJSON = () => {
    // Handle reasoning schema formatting
    try {
      if (reasoningSchemaValue.trim()) {
        const parsedSchema = JSON.parse(reasoningSchemaValue);
        const formattedSchema = JSON.stringify(parsedSchema, null, 2);
        setReasoningSchemaValue(formattedSchema);
        setReasoningSchemaError(undefined);
        setSelectedAgent((prevState) => {
          if (!prevState) return prevState;
          return {
            ...prevState,
            llm_reasoning_schema: parsedSchema,
          };
        });
      } else {
        setReasoningSchemaValue('');
        setReasoningSchemaError(undefined);
        setSelectedAgent((prevState) => {
          if (!prevState) return prevState;
          return {
            ...prevState,
            llm_reasoning_schema: null,
          };
        });
      }
    } catch (e) {
      setReasoningSchemaError('Invalid JSON format');
    }

    // Handle output schema formatting
    try {
      if (outputSchemaValue.trim()) {
        const parsedSchema = JSON.parse(outputSchemaValue);
        const formattedSchema = JSON.stringify(parsedSchema, null, 2);
        setOutputSchemaValue(formattedSchema);
        setOutputSchemaError(undefined);
        setSelectedAgent((prevState) => {
          if (!prevState) return prevState;
          return {
            ...prevState,
            llm_reasoning_schema: parsedSchema,
          };
        });
      } else {
        setOutputSchemaValue('');
        setOutputSchemaError(undefined);
        setSelectedAgent((prevState) => {
          if (!prevState) return prevState;
          return {
            ...prevState,
            llm_reasoning_schema: null,
          };
        });
      }
    } catch (e) {
      setOutputSchemaError('Invalid JSON format');
    }
  };

  return (
    <TextContainer variant="heading-5" isForm={true}>
      <Heading5
        subheader={"Configure the agent's LLM reasoning and output schemas"}
        isBorder={true}
      >
        Reasoning configuration
      </Heading5>
      <CodeEditor
        label="LLM Reasoning Schema"
        value={reasoningSchemaValue}
        onChange={handleReasoningSchemaChange}
        error={reasoningSchemaError}
        disabled={isAgentDisabled}
      />

      <CodeEditor
        label="Output Schema"
        value={outputSchemaValue}
        onChange={handleOutputSchemaChange}
        error={outputSchemaError}
        disabled={isAgentDisabled}
      />

      <div className="flex justify-end">
        <Button
          onClick={handleFormatJSON}
          className="bg-brand-600 hover:bg-brand-700"
          disabled={isAgentDisabled}
        >
          Format JSON
        </Button>
      </div>
    </TextContainer>
  );
};

export default Reasoning;
