import { selectedAgentAtom } from '@/jotai/agents';
import { useAtom } from 'jotai';
import { Body, Heading5 } from '@/components/typography/brand';
import { useState, useRef, useEffect, useCallback } from 'react';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import CodeEditor from '@/components/inputs/CodeEditor';
import { Button } from '@/components/ui/button';
import TestCodeBlockDialog from './components/test-code-block-dialog';
import { useRunCodeBlock } from '../../../../page.state';
import { ActionsReferenceList } from './components/actions-reference-list';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { useRouter } from 'next/navigation';
import { toast } from 'sonner';
import { PostConversationSource } from '../../../../types';
import { detachPostConversationRef, pullLatestPostConversation } from '../../../../actions';
import AttachPostConversationRefDialog from './components/attach-post-conversation-ref-dialog';
import { formatDate } from '@/lib/formatters/formatDate';
import { useIsAgentLocked } from '@/app/(dashboard)/agents/hooks/useIsAgentLocked';

const PostConversationCode = () => {
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const [activeTab, setActiveTab] = useState<string>('code');
  const [isTestDialogOpen, setIsTestDialogOpen] = useState(false);
  const runCodeBlockMutation = useRunCodeBlock();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const router = useRouter();
  const isAgentDisabled = useIsAgentLocked(selectedAgent);
  const isRefAttached = selectedAgent?.post_conversation_source === PostConversationSource.REF;
  const canMutateRef = Boolean(selectedAgent?.is_draft) && !isAgentDisabled;
  const [isPulling, setIsPulling] = useState(false);
  const [isDetaching, setIsDetaching] = useState(false);
  const [isAttachOpen, setIsAttachOpen] = useState(false);

  // Use a ref instead of state for initialLoad to avoid re-renders
  const initialLoadRef = useRef(true);

  // Keep track of content that came from user edits
  const userEditedCodeRef = useRef<string | null>(null);

  // Track if we're currently syncing from agent to local state
  const isSyncingCodeRef = useRef(false);

  const [localPostConvCode, setLocalPostConvCode] = useState<string>(
    selectedAgent?.staged_changes?.post_conversation_code ??
      selectedAgent?.post_conversation_code ??
      '',
  );
  // Track original code separately for diff view
  const [originalPostConvCode, setOriginalPostConvCode] = useState<string>(
    selectedAgent?.post_conversation_code ?? '',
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
    if (selectedAgent?.id) {
      const staged =
        selectedAgent?.staged_changes?.post_conversation_code ??
        selectedAgent?.post_conversation_code ??
        '';
      if (userEditedCodeRef.current !== staged) {
        isSyncingCodeRef.current = true;
        setLocalPostConvCode(staged);
        setTimeout(() => (isSyncingCodeRef.current = false), 50);
      }

      // keep original in sync
      setOriginalPostConvCode(selectedAgent?.post_conversation_code ?? '');
    }
  }, [
    selectedAgent?.id,
    selectedAgent?.post_conversation_code,
    selectedAgent?.staged_changes?.post_conversation_code,
  ]);

  // Handle code change and update agent state
  const handlePostConvCodeChange = useCallback(
    (value: string) => {
      if (isRefAttached) return;
      // Skip if this is the very first load
      if (initialLoadRef.current) return;

      // Skip if we're currently syncing from agent data
      if (isSyncingCodeRef.current) return;

      setLocalPostConvCode(value);

      // Store the user-edited content for reference
      userEditedCodeRef.current = value;

      // Use direct update for more reliable state changes
      if (selectedAgent) {
        if (selectedAgent.staged_changes?.post_conversation_code) {
          setSelectedAgent({
            ...selectedAgent,
            staged_changes: {
              ...selectedAgent.staged_changes,
              post_conversation_code: value,
            },
          });
        } else {
          setSelectedAgent({
            ...selectedAgent,
            post_conversation_code: value,
          });
        }
      }
    },
    [selectedAgent, setSelectedAgent, isRefAttached],
  );

  // Diff resolved handler
  const handlePostConvDiffResolved = useCallback(
    (final: string) => {
      setLocalPostConvCode(final);
      setOriginalPostConvCode(final);

      setSelectedAgent((prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          post_conversation_code: final,
          staged_changes: {
            ...prev.staged_changes,
            post_conversation_code: undefined,
          },
        };
      });
    },
    [setSelectedAgent],
  );

  return (
    <div className="flex flex-col h-screen w-full mt-1">
      <div className="h-[calc(100vh-134px)] overflow-hidden flex flex-col">
        <Heading5 subheader={'Run code after the conversation ends.'} isBorder={true}>
          <span className="flex flex-row items-center w-full">
            <span className="flex-grow">Post conversation code</span>
            <span className="flex-shrink-0">
              {!isRefAttached && (
                <span className="inline-flex px-4 mt-2">
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={!canMutateRef}
                    onClick={() => setIsAttachOpen(true)}
                  >
                    Attach Code
                  </Button>
                </span>
              )}
            </span>
          </span>
        </Heading5>
        {isRefAttached && (
          <div className="px-4 mt-3">
            <div className="border border-border rounded-md p-3 bg-muted/40">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="px-2 py-0.5 text-xs rounded-full bg-primary/10 text-primary border border-primary/30">
                    Using library code
                  </span>
                  <span className="text-sm text-foreground/80">
                    {selectedAgent?.post_conversation_code_ref?.template_name}
                  </span>
                  <span className="text-sm text-foreground/60">
                    v{selectedAgent?.post_conversation_code_ref?.version}
                  </span>
                  {selectedAgent?.post_conversation_code_ref?.status && (
                    <span
                      className={`px-2 py-0.5 text-xs rounded-full border ${
                        selectedAgent.post_conversation_code_ref.status === 'published'
                          ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                          : selectedAgent.post_conversation_code_ref.status === 'draft'
                            ? 'bg-amber-50 text-amber-700 border-amber-200'
                            : 'bg-muted text-foreground/70 border-border'
                      }`}
                    >
                      {selectedAgent.post_conversation_code_ref.status}
                    </span>
                  )}
                </div>
                <div className="flex items-center gap-2">
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() =>
                      selectedAgent?.post_conversation_code_ref?.template_id &&
                      router.push(
                        `/code_blocks/${selectedAgent.post_conversation_code_ref.template_id}`,
                      )
                    }
                  >
                    View Template
                  </Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={!canMutateRef}
                    onClick={() => setIsAttachOpen(true)}
                  >
                    Change Attached Code
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={!canMutateRef || isPulling || !accessToken}
                    onClick={async () => {
                      if (!accessToken || !selectedAgent?.id) return;
                      try {
                        setIsPulling(true);
                        const updated = await pullLatestPostConversation(
                          accessToken,
                          selectedAgent.id,
                        );
                        setSelectedAgent(updated);
                        if (updated.post_conversation_pull_latest) {
                          toast.success('Updated to latest code version');
                        } else {
                          toast.info('Already on latest version');
                        }
                      } catch (e: any) {
                        toast.error(e?.message || 'Failed to pull latest');
                      } finally {
                        setIsPulling(false);
                      }
                    }}
                  >
                    {isPulling ? 'Fetching…' : 'Fetch Latest'}
                  </Button>
                  <Button
                    variant="destructive"
                    size="sm"
                    disabled={!canMutateRef || isDetaching || !accessToken}
                    onClick={async () => {
                      if (!accessToken || !selectedAgent?.id) return;
                      try {
                        setIsDetaching(true);
                        const updated = await detachPostConversationRef(
                          accessToken,
                          selectedAgent.id,
                        );
                        setSelectedAgent(updated);
                        toast.success('Detached code; inline code restored');
                      } catch (e: any) {
                        toast.error(e?.message || 'Failed to detach code');
                      } finally {
                        setIsDetaching(false);
                      }
                    }}
                  >
                    {isDetaching ? 'Detaching…' : 'Detach Code'}
                  </Button>
                </div>
              </div>
              {selectedAgent?.post_conversation_code_ref?.created_by_name && (
                <div className="mt-2 text-xs text-foreground/60">
                  Created by {selectedAgent.post_conversation_code_ref.created_by_name}
                  {selectedAgent.post_conversation_code_ref.created_at && (
                    <> on {formatDate(selectedAgent.post_conversation_code_ref.created_at)}</>
                  )}
                </div>
              )}
            </div>
          </div>
        )}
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
                    <TabsTrigger value="references" className="text-primary px-1" disabled={true}>
                      Callable functions:
                    </TabsTrigger>
                    <TabsTrigger
                      value="actions"
                      className="text-primary data-[state=active]:border-b-2 data-[state=active]:border-primary data-[state=active]:text-primary data-[state=active]:shadow-none bg-transparent px-1 rounded-none"
                    >
                      APIs
                    </TabsTrigger>
                  </TabsList>
                </div>
              </div>

              <div className="h-[calc(100vh-260px)] overflow-hidden">
                <TabsContent value="code" className="h-full mt-0">
                  <CodeEditor
                    original={
                      selectedAgent?.staged_changes?.post_conversation_code
                        ? originalPostConvCode
                        : undefined
                    }
                    value={
                      selectedAgent?.staged_changes?.post_conversation_code ?? localPostConvCode
                    }
                    onChange={handlePostConvCodeChange}
                    onDiffResolved={handlePostConvDiffResolved}
                    language="python"
                    placeholder="Enter your Python code here..."
                    disabled={isAgentDisabled || isRefAttached}
                  />
                </TabsContent>
                <TabsContent value="actions" className="h-full mt-0">
                  <ActionsReferenceList />
                </TabsContent>
              </div>
            </Tabs>
          </div>
        </div>
      </div>

      {/* Footer controls */}
      {activeTab === 'code' && (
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
          <div>{activeTab === 'code' && <Body>Syntax: Python</Body>}</div>
          <div className="w-[30%]" />
        </div>
      )}

      {/* Test Dialog */}
      <TestCodeBlockDialog
        open={isTestDialogOpen}
        onOpenChange={setIsTestDialogOpen}
        currentBlock={{
          name: 'post_conversation_code',
          code: localPostConvCode,
          input_schema: {},
          is_active: true,
          description: 'Post conversation code that runs after the conversation ends',
        }}
        selectedAgent={selectedAgent}
        runCodeBlockMutation={runCodeBlockMutation}
      />
      <AttachPostConversationRefDialog
        open={isAttachOpen}
        onOpenChange={setIsAttachOpen}
        initialTemplateId={selectedAgent?.post_conversation_code_ref?.template_id}
      />
    </div>
  );
};

export default PostConversationCode;
