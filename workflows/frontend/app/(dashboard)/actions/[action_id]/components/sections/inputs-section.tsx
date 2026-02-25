import React from 'react';
import CodeEditor from '@/components/inputs/CodeEditor';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs';
import { JsonSchemaViewer } from '../json-schema-validator';
import { StackedInputs, StackedInputItem } from '@/components/inputs/StackedInputs';
import { EmptyCard } from '@/app/components/cards/emptyCard';
import { Webhook, AlertCircle } from 'lucide-react';
import { cn } from '@/lib/utils';
import useIsLeastRole from '@/hooks/auth/useIsLeastRole';
import { AuthRole } from '@/types/auth';

interface HeaderRow extends StackedInputItem {
  key: string;
  value: string;
  primaryValue: string;
  secondaryValue: string;
}

interface InputsSectionProps {
  headers: { key: string; value: string }[];
  onHeadersChange: (headers: { key: string; value: string }[]) => void;
  schema: string;
  onSchemaChange: (value: string) => void;
  testBody: string;
  onTestBodyChange: (value: string) => void;
  testResult: any;
  onTest: () => void;
  activeTab: string;
  setActiveTab: (tab: string) => void;
  loading: boolean;
}

export const InputsSection: React.FC<InputsSectionProps> = ({
  headers,
  onHeadersChange,
  schema,
  onSchemaChange,
  testBody,
  onTestBodyChange,
  testResult,
  onTest,
  activeTab,
  setActiveTab,
  loading,
}) => {
  const isInternalOwner = useIsLeastRole(AuthRole.INTERNAL_OWNER);

  const mappedHeaders: HeaderRow[] = headers.map((h) => ({
    ...h,
    primaryValue: h.key,
    secondaryValue: h.value,
  }));

  const handleHeaderChange = (index: number, field: string, value: string | number) => {
    const newHeaders = mappedHeaders.map((h) => ({ ...h }));
    if (!newHeaders[index]) {
      newHeaders[index] = { key: '', value: '', primaryValue: '', secondaryValue: '' };
    }
    if (field === 'key') {
      newHeaders[index].key = value as string;
      newHeaders[index].primaryValue = value as string;
    } else if (field === 'value') {
      newHeaders[index].value = value as string;
      newHeaders[index].secondaryValue = value as string;
    }
    onHeadersChange(newHeaders.map(({ key, value }) => ({ key, value })));
  };

  const handleHeaderRemove = (index: number) => {
    const newHeaders = mappedHeaders.filter((_, i) => i !== index);
    onHeadersChange(newHeaders.map(({ key, value }) => ({ key, value })));
  };

  let schemaProperties;
  let schemaError = false;
  try {
    schemaProperties = <JsonSchemaViewer schema={schema} />;
  } catch {
    schemaError = true;
  }

  return (
    <div className="flex flex-col min-h-[400px] w-full" style={{ height: 'calc(100vh - 160px)' }}>
      <div className="flex-1 flex flex-col overflow-hidden">
        <Tabs
          value={activeTab}
          onValueChange={setActiveTab}
          className="w-full mt-2 flex-1 flex flex-col overflow-hidden"
        >
          <TabsList className="mb-4 gap-4 flex justify-start bg-transparent">
            <TabsTrigger
              value="headers"
              className="text-primary data-[state=active]:border-b-2 data-[state=active]:border-purple-600 data-[state=active]:text-primary data-[state=active]:shadow-none bg-transparent px-1 rounded-none"
            >
              HTTP Headers
            </TabsTrigger>
            <TabsTrigger
              value="schema"
              className="text-primary data-[state=active]:border-b-2 data-[state=active]:border-purple-600 data-[state=active]:text-primary data-[state=active]:shadow-none bg-transparent px-1 rounded-none"
            >
              JSON Schema
            </TabsTrigger>
            <TabsTrigger
              value="body"
              className="text-primary data-[state=active]:border-b-2 data-[state=active]:border-purple-600 data-[state=active]:text-primary data-[state=active]:shadow-none bg-transparent px-1 rounded-none"
            >
              Body
            </TabsTrigger>
          </TabsList>
          <TabsContent value="headers" className="flex-1 overflow-hidden">
            <div className="rounded-md px-4 h-full overflow-auto">
              <StackedInputs
                items={
                  mappedHeaders.length === 0
                    ? [
                        {
                          key: '',
                          value: '',
                          primaryValue: '',
                          secondaryValue: '',
                        },
                      ]
                    : mappedHeaders
                }
                onItemChange={handleHeaderChange}
                onItemRemove={handleHeaderRemove}
                onItemAdd={() => onHeadersChange([...headers, { key: '', value: '' }])}
                primaryLabel="Header Key"
                secondaryLabel="Header Value"
                primaryPlaceholder="Enter header key..."
                secondaryPlaceholder="Enter header value..."
                primaryFieldName="key"
                secondaryFieldName="value"
                primaryWidth="flex-1"
                secondaryWidth="flex-1"
                disableFirstRemoveButton={mappedHeaders?.length <= 1}
              />
              {isInternalOwner && (
                <p className="text-xs text-muted-foreground mt-4">
                  Use <code className="bg-muted px-1 rounded text-xs">{'{{ SECRET_NAME }}'}</code>{' '}
                  to reference team secrets.{' '}
                  <a href="/secrets" className="text-primary hover:underline">
                    View available secrets
                  </a>
                </p>
              )}
            </div>
          </TabsContent>
          <TabsContent value="schema" className="flex-1 overflow-hidden">
            <div className="flex gap-4 h-full rounded-md">
              <div className="w-1/2 rounded-md overflow-auto">
                <CodeEditor
                  value={schema}
                  onChange={onSchemaChange}
                  language="json-schema"
                  className="h-full"
                />
              </div>
              <div className="w-1/2 bg-background-secondary rounded-md p-4 overflow-auto">
                {schemaError ? (
                  <EmptyCard
                    header="Invalid JSON Schema"
                    description="Please check your JSON syntax and try again."
                    icon={AlertCircle}
                    className="h-full"
                  />
                ) : (
                  schemaProperties
                )}
              </div>
            </div>
          </TabsContent>
          <TabsContent value="body" className="flex-1 overflow-auto">
            <div className="flex gap-4 min-h-full rounded-md">
              <div className="w-full rounded-md overflow-hidden">
                <CodeEditor
                  value={testBody}
                  onChange={onTestBodyChange}
                  language="json-schema"
                  className="h-full w-full"
                />
              </div>
            </div>
          </TabsContent>
        </Tabs>
      </div>
      <div className="w-full border-t p-4 overflow-auto mt-4" style={{ height: '35vh' }}>
        {testResult ? (
          <div className="h-full flex flex-col">
            <div className="flex justify-between items-center mb-2">
              <div className="text-sm font-medium">Response body</div>
              <div
                className={cn(
                  'px-2 py-1 rounded-md text-xs font-medium',
                  testResult.status_code >= 200 && testResult.status_code < 300
                    ? 'bg-green-500/10 text-green-500'
                    : 'bg-red-500/10 text-red-500',
                )}
              >
                {testResult.status_code}
              </div>
            </div>
            <pre className="whitespace-pre-wrap text-xs flex-1">
              {typeof testResult === 'string' ? testResult : JSON.stringify(testResult, null, 2)}
            </pre>
          </div>
        ) : (
          <EmptyCard
            header="Test Results"
            description="Run a test to see the results here."
            icon={Webhook}
            className="h-full"
          />
        )}
      </div>
    </div>
  );
};
