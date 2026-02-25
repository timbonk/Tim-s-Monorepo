'use client';

import { SystemPromptStatus } from '@/app/(dashboard)/agents/types';
import CodeEditor from '../../common/code-editor';
import { RootState } from '@/app/state';
import { setInitializationValues } from '@/app/state/playgroundSlice';
import { TextContainer } from '@/components/containers/TextContainer';
import { Heading5 } from '@/components/typography/brand';
import { Button } from '@/components/ui/button';
import { selectedAgentAtom } from '@/jotai/agents';
import { useAtom } from 'jotai';
import { useState } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import { useIsAgentLocked } from '@/app/(dashboard)/agents/hooks/useIsAgentLocked';

const ProcessingCode = () => {
  const dispatch = useDispatch();
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const isAgentDisabled = useIsAgentLocked(selectedAgent);

  const variable_store_values = useSelector(
    (state: RootState) => state.agents.initialization_values,
  );

  const [schemaValue, setSchemaValue] = useState(
    JSON.stringify(selectedAgent?.variable_store_schema ?? null, null, 2),
  );
  const [initializationSchemaValue, setInitializationSchemaValue] = useState(
    JSON.stringify(selectedAgent?.initialization_schema ?? null, null, 2),
  );
  const [valuesValue, setValuesValue] = useState(
    JSON.stringify(variable_store_values ?? {}, null, 2),
  );
  const [valuesError, setValuesError] = useState<string>();

  const handlePreprocessingCodeChange = (value: string) => {
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        preprocessing_code: value,
      };
    });
  };

  const handlePostprocessingCodeChange = (value: string) => {
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        postprocessing_code: value,
      };
    });
  };

  const handleFormatJSON = () => {
    // Handle schema formatting
    try {
      if (schemaValue.trim()) {
        const parsedSchema = JSON.parse(schemaValue);
        const formattedSchema = JSON.stringify(parsedSchema, null, 2);
        setSchemaValue(formattedSchema);
        setSelectedAgent((prevState) => {
          if (!prevState) return prevState;
          return {
            ...prevState,
            variable_store_schema: parsedSchema,
          };
        });
      } else {
        setSchemaValue('');
        setSelectedAgent((prevState) => {
          if (!prevState) return prevState;
          return {
            ...prevState,
            variable_store_schema: null,
          };
        });
      }
    } catch (e) {}

    // Handle initialization schema formatting
    try {
      if (initializationSchemaValue.trim()) {
        const parsedInitSchema = JSON.parse(initializationSchemaValue);
        const formattedInitSchema = JSON.stringify(parsedInitSchema, null, 2);
        setInitializationSchemaValue(formattedInitSchema);
        setSelectedAgent((prevState) => {
          if (!prevState) return prevState;
          return {
            ...prevState,
            initialization_schema: parsedInitSchema,
          };
        });
      } else {
        setInitializationSchemaValue('');
        setSelectedAgent((prevState) => {
          if (!prevState) return prevState;
          return {
            ...prevState,
            initialization_schema: null,
          };
        });
      }
    } catch (e) {}

    // Handle values formatting
    try {
      if (valuesValue.trim()) {
        const parsedValues = JSON.parse(valuesValue);
        const formattedValues = JSON.stringify(parsedValues, null, 2);
        setValuesValue(formattedValues);
        setValuesError(undefined);
        dispatch(
          setInitializationValues({
            values: parsedValues,
          }),
        );
      } else {
        setValuesValue('');
        setValuesError(undefined);
        dispatch(
          setInitializationValues({
            values: {},
          }),
        );
      }
    } catch (e) {
      setValuesError('Invalid JSON format');
    }
  };

  return (
    <TextContainer variant="heading-5" isForm={true}>
      <Heading5
        subheader={'Configure the variable store schema and initial values'}
        isBorder={true}
      >
        Processing code
      </Heading5>
      <div className="space-y-8">
        <CodeEditor
          label="Preprocessing Code"
          value={selectedAgent?.preprocessing_code ?? ''}
          onChange={handlePreprocessingCodeChange}
          error={valuesError}
          disabled={isAgentDisabled}
        />

        <CodeEditor
          label="Postprocessing Code"
          value={selectedAgent?.postprocessing_code ?? ''}
          onChange={handlePostprocessingCodeChange}
          error={valuesError}
          disabled={isAgentDisabled}
        />
        <div className="flex justify-end mt-2">
          <Button onClick={handleFormatJSON} disabled={isAgentDisabled}>
            Format JSON
          </Button>
        </div>
      </div>
    </TextContainer>
  );
};

export default ProcessingCode;
