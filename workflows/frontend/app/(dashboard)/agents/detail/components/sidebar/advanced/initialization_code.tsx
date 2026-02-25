import { selectedAgentAtom, activeFileAtom } from '@/jotai/agents';
import { useAtom } from 'jotai';
import { Body, BodySmall, Heading5 } from '@/components/typography/brand';
import { useState, useRef, useEffect, useCallback, useMemo } from 'react';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import CodeEditor from '@/components/inputs/CodeEditor';
import { Accordion } from '@/components/ui/accordion';
import { Blocks } from 'lucide-react';
import { Button } from '@/components/ui/button';
import TestCodeBlockDialog from './components/test-code-block-dialog';
import { useRunCodeBlock } from '../../../../page.state';
import { ActionsReferenceList } from './components/actions-reference-list';
import { AgentDetailFiles, AgentDetailFolders } from '../../../../types';
import { useRouter } from 'next/navigation';
import { APP_ROUTES } from '@/app/routes';
import { useIsAgentLocked } from '@/app/(dashboard)/agents/hooks/useIsAgentLocked';

const InitializationCode = () => {
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const [activeFile, setActiveFile] = useAtom(activeFileAtom);
  const router = useRouter();
  const isAgentDisabled = useIsAgentLocked(selectedAgent);

  const [activeTab, setActiveTab] = useState<string>('code');
  const [isTestDialogOpen, setIsTestDialogOpen] = useState(false);
  const runCodeBlockMutation = useRunCodeBlock();

  // Use a ref instead of state for initialLoad to avoid re-renders
  const initialLoadRef = useRef(true);

  // Keep track of content that came from user edits
  const userEditedCodeRef = useRef<string | null>(null);
  const userEditedSchemaRef = useRef<string | null>(null);

  // Track if we're currently syncing from agent to local state
  const isSyncingCodeRef = useRef(false);
  const isSyncingSchemaRef = useRef(false);

  const [localInitCode, setLocalInitCode] = useState<string>(
    selectedAgent?.staged_changes?.initialization_code ?? selectedAgent?.initialization_code ?? '',
  );
  // Track "original" code separately so `original` and `value` arrive in the same render
  const [originalInitCode, setOriginalInitCode] = useState<string>(
    selectedAgent?.initialization_code ?? '',
  );

  // Track local initialization schema state, preferring staged schema if present
  const [localInitSchema, setLocalInitSchema] = useState<any>(
    selectedAgent?.staged_changes?.initialization_schema ?? selectedAgent?.initialization_schema,
  );

  // Clear initialLoad after a timeout
  useEffect(() => {
    const timer = setTimeout(() => {
      initialLoadRef.current = false;
    }, 300);

    return () => clearTimeout(timer);
  }, []);

  // Update local state when selectedAgent changes
  useEffect(() => {
    if (!selectedAgent?.id) return;

    // --- Sync initialization_code (existing logic) ---
    const stagedInitCode =
      selectedAgent?.staged_changes?.initialization_code ??
      selectedAgent?.initialization_code ??
      '';
    if (userEditedCodeRef.current !== stagedInitCode) {
      isSyncingCodeRef.current = true;
      setLocalInitCode(stagedInitCode);
      setTimeout(() => {
        isSyncingCodeRef.current = false;
      }, 50);
    }

    // Keep originalInitCode in sync with backend original
    setOriginalInitCode(selectedAgent?.initialization_code ?? '');

    // --- Sync initialization_schema (new logic) ---
    const stagedSchema =
      selectedAgent?.staged_changes?.initialization_schema ?? selectedAgent?.initialization_schema;
    const stringifiedSchema = JSON.stringify(stagedSchema);
    if (userEditedSchemaRef.current !== stringifiedSchema) {
      isSyncingSchemaRef.current = true;
      setLocalInitSchema(stagedSchema);
      setTimeout(() => {
        isSyncingSchemaRef.current = false;
      }, 50);
    }
  }, [
    selectedAgent?.id,
    selectedAgent?.initialization_code,
    selectedAgent?.initialization_schema,
    selectedAgent?.staged_changes?.initialization_code,
    selectedAgent?.staged_changes?.initialization_schema,
  ]);

  // Unified change handler for initialization code OR schema
  const handleInitChange = useCallback(
    (field: 'initialization_code' | 'initialization_schema') => (raw: string) => {
      // Guard: skip very first render
      if (initialLoadRef.current) return;

      let value: any = raw;

      if (field === 'initialization_code') {
        if (isSyncingCodeRef.current) return;

        setLocalInitCode(raw);
        userEditedCodeRef.current = raw;
      } else {
        // field === "initialization_schema"
        if (isSyncingSchemaRef.current) return;

        userEditedSchemaRef.current = raw.trim();
        try {
          value = JSON.parse(raw.trim());
        } catch (e) {
          console.error('Invalid JSON in initialization schema:', e);
          return;
        }
        setLocalInitSchema(value);
      }

      if (!selectedAgent) return;

      if (selectedAgent.staged_changes?.[field] !== undefined) {
        setSelectedAgent({
          ...selectedAgent,
          staged_changes: {
            ...selectedAgent.staged_changes,
            [field]: value,
          },
        });
      } else {
        setSelectedAgent({
          ...selectedAgent,
          [field]: value,
        });
      }
    },
    [selectedAgent, setSelectedAgent],
  );

  /**
   * Unified diff-resolution handler for initialization code or schema.
   *   field = "initialization_code" | "initialization_schema"
   */
  const resolveInitDiff = useCallback(
    (field: 'initialization_code' | 'initialization_schema') => (final: string) => {
      if (field === 'initialization_schema') {
        // JSON-parse schema
        let parsed: any;
        try {
          parsed = JSON.parse(final.trim());
        } catch (e) {
          console.error('Invalid JSON while resolving initialization schema diff:', e);
          return;
        }
        // Update local state
        setLocalInitSchema(parsed);
      } else {
        // initialization_code: plain string
        setLocalInitCode(final);
        setOriginalInitCode(final);
      }
      // Promote to live & clear staged
      setSelectedAgent((prev) =>
        prev
          ? {
              ...prev,
              [field]: final,
              staged_changes: {
                ...prev.staged_changes,
                [field]: undefined,
              },
            }
          : prev,
      );
    },
    [setSelectedAgent],
  );

  // Stringify schema with memoization to avoid unnecessary re-renders
  const stringifiedSchema = useMemo(() => {
    try {
      return JSON.stringify(localInitSchema, null, 2);
    } catch (e) {
      return '{}';
    }
  }, [localInitSchema]);

  const handleSelectCodeBlock = useCallback(
    (blockName: string) => {
      if (!selectedAgent?.id) return;

      router.push(
        APP_ROUTES.AGENTS.DETAIL.TAB(
          AgentDetailFolders.ADVANCED + '_' + AgentDetailFiles.CODE_BLOCKS,
          selectedAgent.id,
        ),
      );
      setActiveFile({
        folder: AgentDetailFolders.ADVANCED,
        file: AgentDetailFiles.CODE_BLOCKS,
        section: blockName,
      });
    },
    [router, selectedAgent?.id, setActiveFile],
  );

  return (
    <div className="flex flex-col h-screen w-full mt-1">
      <div className="h-[calc(100vh-134px)] overflow-hidden flex flex-col">
        <div>
          <Heading5
            subheader={'Run code and update global variables before the conversation begins.'}
            isBorder={true}
          >
            Initialization code
          </Heading5>
        </div>
        <div className="flex flex-col h-full flex-grow">
          {/* Tabs and content */}
          <div className="flex flex-col flex-grow h-[calc(100vh-300px)] my-4">
            <Tabs value={activeTab} onValueChange={setActiveTab} className="flex flex-col h-full">
              <div className="flex items-center justify-between border-b border-border">
                <div>
                  <TabsList className="bg-transparent flex w-full gap-4 mb-2">
                    <TabsTrigger
                      value="code"
                      className="text-primary data-[state=active]:border-b-2 data-[state=active]:border-primary data-[state=active]:text-primary data-[state=active]:shadow-none bg-transparent px-1 rounded-none"
                    >
                      Code
                    </TabsTrigger>
                    <TabsTrigger
                      value="input-schema"
                      className="text-primary data-[state=active]:border-b-2 data-[state=active]:border-primary data-[state=active]:text-primary data-[state=active]:shadow-none bg-transparent px-1 rounded-none"
                    >
                      Input schema
                    </TabsTrigger>
                    <TabsTrigger value="references" className="text-primary px-1" disabled={true}>
                      Callable functions:
                    </TabsTrigger>
                    <TabsTrigger
                      value="actions"
                      className="text-primary data-[state=active]:border-b-2 data-[state=active]:border-primary data-[state=active]:text-primary data-[state=active]:shadow-none bg-transparent px-1 rounded-none"
                    >
                      APIs
                    </TabsTrigger>
                    <TabsTrigger
                      value="code-blocks"
                      className="text-primary data-[state=active]:border-b-2 data-[state=active]:border-primary data-[state=active]:text-primary data-[state=active]:shadow-none bg-transparent px-1 rounded-none"
                    >
                      Shared code
                    </TabsTrigger>
                  </TabsList>
                </div>
              </div>

              <div className="h-[calc(100vh-260px)] overflow-hidden">
                <TabsContent value="code" className="h-full mt-0">
                  <CodeEditor
                    original={
                      selectedAgent?.staged_changes?.initialization_code
                        ? originalInitCode
                        : undefined
                    }
                    value={selectedAgent?.staged_changes?.initialization_code ?? localInitCode}
                    onChange={handleInitChange('initialization_code')}
                    onDiffResolved={resolveInitDiff('initialization_code')}
                    disabled={isAgentDisabled}
                  />
                </TabsContent>

                <TabsContent value="input-schema" className="h-full mt-0">
                  <div className="h-full w-full">
                    <CodeEditor
                      original={
                        selectedAgent?.staged_changes?.initialization_schema !== undefined
                          ? JSON.stringify(selectedAgent?.initialization_schema ?? {}, null, 2)
                          : undefined
                      }
                      value={JSON.stringify(localInitSchema ?? {}, null, 2)}
                      onChange={handleInitChange('initialization_schema')}
                      onDiffResolved={resolveInitDiff('initialization_schema')}
                      language="json-schema"
                      placeholder="Enter your JSON schema here..."
                      disabled={isAgentDisabled}
                    />
                  </div>
                </TabsContent>

                <TabsContent value="actions" className="h-full mt-0">
                  <ActionsReferenceList />
                </TabsContent>

                <TabsContent value="code-blocks" className="h-full mt-0">
                  <div className="h-full w-full overflow-auto">
                    {selectedAgent?.executable_code_blocks &&
                    selectedAgent.executable_code_blocks.length > 0 ? (
                      <Accordion type="multiple" className="w-full">
                        {selectedAgent.executable_code_blocks.map((code_block, idx) => (
                          <div
                            className={`w-full pr-4 py-2 ${
                              idx !== selectedAgent.executable_code_blocks.length - 1 && 'border-b'
                            }`}
                            key={code_block.name + idx}
                          >
                            <div className="flex items-center gap-2">
                              <div className="bg-green-900/20 p-1 rounded-sm">
                                <Blocks className="w-4 h-4 text-green-900" />
                              </div>
                              <div className="flex flex-col items-start">
                                <span
                                  role="link"
                                  tabIndex={0}
                                  onClick={() => handleSelectCodeBlock(code_block.name)}
                                  onKeyDown={(e) => {
                                    if (e.key === 'Enter' || e.key === ' ') {
                                      e.preventDefault();
                                      e.stopPropagation();
                                      handleSelectCodeBlock(code_block.name);
                                    }
                                  }}
                                  className="cursor-pointer hover:underline focus:underline"
                                >
                                  <BodySmall>{code_block.name}</BodySmall>
                                </span>
                              </div>
                            </div>
                            {code_block.description && (
                              <BodySmall className="mb-1 mt-2 text-secondary">
                                {code_block.description}
                              </BodySmall>
                            )}
                          </div>
                        ))}
                      </Accordion>
                    ) : (
                      <div className="flex flex-col items-center justify-center h-full text-muted-foreground">
                        <p>No shared code available</p>
                      </div>
                    )}
                  </div>
                </TabsContent>
              </div>
            </Tabs>
          </div>
        </div>
      </div>

      {/* Footer controls */}
      {['code', 'input-schema'].includes(activeTab) && (
        <div className="h-[54px] bg-background border-t border-border px-4 py-3 flex items-center justify-between z-10">
          <div className="flex items-center gap-2 w-[30%]">
            <Button
              variant="default"
              size="sm"
              onClick={() => setIsTestDialogOpen((prevState) => !prevState)}
              disabled={isAgentDisabled}
              className="gap-1"
            >
              Run test
            </Button>
          </div>
          <div>
            {['code', 'input-schema'].includes(activeTab) && (
              <Body>Syntax: {activeTab === 'code' ? 'Python' : 'JSON'}</Body>
            )}
          </div>
          <div className="w-[30%]" />
        </div>
      )}

      {/* Test Dialog */}
      <TestCodeBlockDialog
        open={isTestDialogOpen}
        onOpenChange={setIsTestDialogOpen}
        currentBlock={{
          name: 'initialization_code',
          code: localInitCode,
          input_schema: localInitSchema,
          is_active: true,
          description: 'Initialization code that runs before the conversation begins',
        }}
        selectedAgent={selectedAgent}
        runCodeBlockMutation={runCodeBlockMutation}
      />
    </div>
  );
};

export default InitializationCode;
