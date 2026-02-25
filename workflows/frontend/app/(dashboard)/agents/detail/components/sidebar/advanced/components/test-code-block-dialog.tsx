import { useCallback, useState } from 'react';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Loader2 } from 'lucide-react';
import CodeEditor from '@/components/inputs/CodeEditor';
import { Body, BodySmall } from '@/components/typography/brand';
import { ExecutableCode, Agent } from '../../../../../types';
import { testHistoryAtom } from '@/jotai/agents';
import { useAtom } from 'jotai';
import { generateDefaultJSONObjectValues } from '@/lib/objects/generateDefaultJSONObjectValues';

interface TestCodeBlockDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  currentBlock: ExecutableCode | null;
  selectedAgent: Agent | null;
  runCodeBlockMutation: any;
}

const TestCodeBlockDialog = ({
  open,
  onOpenChange,
  currentBlock,
  selectedAgent,
  runCodeBlockMutation,
}: TestCodeBlockDialogProps) => {
  const [testHistory, setTestHistory] = useAtom(testHistoryAtom);
  const [testEditorKey, setTestEditorKey] = useState(0);
  const agentTemplateId = selectedAgent?.agent_template?.id || 'unknown';
  const codeBlockName = currentBlock?.name || 'unknown';
  const testKey = `${agentTemplateId}:${codeBlockName}`;

  // Always derive from atom
  const testInput = testHistory[testKey]?.input ?? '{}';
  const testResponse = testHistory[testKey]?.response ?? null;

  // Update input in atom
  const handleTestInputChange = useCallback(
    (val: string) => {
      // If input is empty or just whitespace/empty object, try to generate default values
      if (!val.trim() || val.trim() === '{}') {
        try {
          // Combine input schema and variable store schema
          const combinedSchema = {
            type: 'object',
            properties: {
              ...(currentBlock?.input_schema?.properties || {}),
              ...(selectedAgent?.variable_store_schema?.properties || {}),
            },
          };
          const defaultValues = generateDefaultJSONObjectValues(combinedSchema);
          val = JSON.stringify(defaultValues, null, 2);
        } catch (e) {
          console.error('Error generating default values:', e);
          val = '{}';
        }
      }

      setTestHistory((prev) => ({
        ...prev,
        [testKey]: { input: val, response: prev[testKey]?.response ?? null },
      }));
    },
    [setTestHistory, testKey, currentBlock?.input_schema, selectedAgent?.variable_store_schema],
  );

  // Save to history on test
  const handleTestCodeBlock = useCallback(() => {
    if (!currentBlock?.name || !selectedAgent) return;
    try {
      const parsedInput = JSON.parse(testInput);
      runCodeBlockMutation.mutate(
        {
          activeCodeBlock: currentBlock.name,
          selectedAgent: selectedAgent,
          testInput: parsedInput,
        },
        {
          onSuccess: (response: any) => {
            const resp = Array.isArray(response) ? response[0] : response;
            setTestHistory((prev) => ({
              ...prev,
              [testKey]: { input: testInput, response: resp },
            }));
          },
          onError: (error: any) => {
            console.error('Error testing shared code:', error);
            setTestHistory((prev) => ({
              ...prev,
              [testKey]: { input: testInput, response: null },
            }));
          },
        },
      );
    } catch (e) {
      console.error('Invalid JSON input:', e);
      setTestHistory((prev) => ({
        ...prev,
        [testKey]: { input: testInput, response: null },
      }));
    }
  }, [currentBlock?.name, selectedAgent, runCodeBlockMutation, testInput, testKey, setTestHistory]);

  // Reset test input/response for this key
  const handleResetTest = useCallback(() => {
    setTestHistory((prev) => {
      const newHistory = { ...prev };
      newHistory[testKey] = { input: '{}', response: null };
      return newHistory;
    });
    setTestEditorKey((k) => k + 1);
  }, [testKey, setTestHistory]);

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="min-w-[300px] max-w-[80%] h-[90vh] flex flex-col">
        <DialogHeader>
          <DialogTitle>Test your code</DialogTitle>
          <DialogDescription>
            Enter test input as a JSON object to test this code.
          </DialogDescription>
        </DialogHeader>
        {/* Main content: code editor (left) and schemas (right) */}
        <div className="flex flex-row gap-4 flex-1 min-h-0">
          {/* Left: Code editor */}
          <div className="flex-1 min-w-0">
            <CodeEditor
              key={testEditorKey}
              value={testInput}
              onChange={handleTestInputChange}
              language="json-schema"
              placeholder="Enter your test input as JSON..."
              disabled={runCodeBlockMutation.isPending}
            />
          </div>
          {/* Right: Reference panel */}
          <div className="flex flex-col flex-1 min-w-0 border border-border px-4 py-2 overflow-auto">
            <div className="mb-4">
              <Body className="font-semibold mb-1">Input Schema</Body>
              <pre className="text-[12px] bg-background rounded p-2 overflow-auto">
                {currentBlock?.input_schema
                  ? JSON.stringify(currentBlock.input_schema, null, 2)
                  : 'No input schema defined'}
              </pre>
            </div>
            <div>
              <Body className="font-semibold mb-1">Global Variables</Body>
              <pre className="text-[12px] bg-background rounded p-2 overflow-auto">
                {selectedAgent?.variable_store_schema
                  ? JSON.stringify(selectedAgent.variable_store_schema, null, 2)
                  : 'No global variables schema defined'}
              </pre>
            </div>
          </div>
        </div>
        {/* Output area: always visible at the bottom */}
        <div className="w-full h-64">
          <Body className="font-medium mb-2">Response:</Body>
          <div
            className={`border rounded-md p-4 bg-background h-[calc(100%-1rem)] overflow-auto ${testResponse ? (testResponse.error ? 'bg-red-500/10' : testResponse.status_code === 200 ? 'bg-green-500/10' : 'bg-muted/10') : ''}`}
          >
            {testResponse ? (
              testResponse.error ? (
                <>
                  <BodySmall className="text-destructive font-semibold">
                    Error: {testResponse.error}
                  </BodySmall>
                  <pre className="text-xs mt-2">{JSON.stringify(testResponse, null, 2)}</pre>
                </>
              ) : (
                <pre className="text-sm text-green-700">
                  {JSON.stringify(testResponse, null, 2)}
                </pre>
              )
            ) : (
              <BodySmall isSecondary={true}>Your test responses will appear here.</BodySmall>
            )}
          </div>
        </div>
        <DialogFooter className="mt-4">
          <div className="flex justify-between w-full">
            <div>
              <Button
                variant="none"
                size="sm"
                onClick={handleResetTest}
                className="text-muted-foreground"
              >
                Reset test
              </Button>
            </div>
            <div className="flex gap-2">
              <Button
                variant="outline"
                size="sm"
                onClick={() => onOpenChange(false)}
                disabled={runCodeBlockMutation.isPending}
              >
                Close
              </Button>
              <Button
                size="sm"
                onClick={handleTestCodeBlock}
                disabled={runCodeBlockMutation.isPending}
              >
                {runCodeBlockMutation.isPending ? (
                  <>
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                    Running...
                  </>
                ) : (
                  'Run Test'
                )}
              </Button>
            </div>
          </div>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export default TestCodeBlockDialog;
