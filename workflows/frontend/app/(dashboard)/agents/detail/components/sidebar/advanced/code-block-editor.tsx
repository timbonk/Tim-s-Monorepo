import { ExecutableCode } from '../../../../types';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { selectedAgentAtom, activeFileAtom } from '@/jotai/agents';
import { useAtom } from 'jotai';
import { Plus, Trash2, ChevronDown, Code2 } from 'lucide-react';
import { Body, Heading5 } from '@/components/typography/brand';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import { useState, useRef, useCallback, useEffect, useMemo } from 'react';
import { SwitchText } from '@/components/ui/switch-text';
import { formatDate } from '@/lib/formatters/formatDate';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { EmptyCard } from '@/app/components/cards/emptyCard';
import CodeEditor from '@/components/inputs/CodeEditor';
import { useRouter } from 'next/navigation';
import { isSnakeCase } from '@/lib/strings/isSnakeCase';
import { cn } from '@/lib/utils';
import {
  DEFAULT_CODE_BLOCK_CODE_TEMPLATE,
  DEFAULT_JSON_SCHEMA_TEMPLATE,
} from '../../../../constants';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { useRunCodeBlock } from '../../../../page.state';
import AttachExecutableBlockRefDialog from './components/attach-executable-block-ref-dialog';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { detachExecutableBlockRef, pullLatestExecutableBlock } from '../../../../actions';
import { toast } from 'sonner';
import TestCodeBlockDialog from './components/test-code-block-dialog';
import { ActionsReferenceList } from './components/actions-reference-list';
import { useIsAgentLocked } from '@/app/(dashboard)/agents/hooks/useIsAgentLocked';

const CodeBlockEditor = () => {
  // Add state for delete dialog
  const [isDeleteDialogOpen, setIsDeleteDialogOpen] = useState(false);
  const [blockToDelete, setBlockToDelete] = useState<number | null>(null);

  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const [selectedBlockIndex, setSelectedBlockIndex] = useState<number>(0);
  const [activeBlockName, setActiveBlockName] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<string>('code');
  const [activeFile, setActiveFile] = useAtom(activeFileAtom);

  const router = useRouter();
  const isAgentDisabled = useIsAgentLocked(selectedAgent);

  // Add effect to handle activeFile.section: when external flows (like attach)
  // request selecting a block, update both index and active name.
  useEffect(() => {
    const target = activeFile.section?.trim();
    if (target) {
      const codeBlocks = selectedAgent?.executable_code_blocks ?? [];
      const sorted = [...codeBlocks].sort(
        (a, b) => (b?.is_active === true ? 1 : 0) - (a?.is_active === true ? 1 : 0),
      );
      const blockIndex = sorted.findIndex((block) => block.name === target);
      if (blockIndex !== -1) {
        setSelectedBlockIndex(blockIndex);
        setActiveBlockName(target);
        try {
          localStorage.setItem('activeCodeBlockName', target);
        } catch {}
      }
      // Only update the section value, preserve other activeFile properties
      setActiveFile((prevState) => ({ ...prevState, section: '' }));
    }
  }, [activeFile.section, selectedAgent?.executable_code_blocks]);

  // Add ref to track if a state update is in progress
  const isUpdatingRef = useRef(false);

  const codeBlocks = selectedAgent?.executable_code_blocks ?? [];

  const stagedBlocks = selectedAgent?.staged_changes?.code_block || {};

  // Merge newly created blocks from staged_changes that don't exist in executable_code_blocks yet
  const mergedCodeBlocks = [...codeBlocks];
  Object.entries(stagedBlocks).forEach(([blockName, stagedBlock]) => {
    // If this block doesn't exist in executable_code_blocks, add it as a new block
    if (!codeBlocks.some((block) => block.name === blockName)) {
      mergedCodeBlocks.push({
        name: blockName,
        description: '',
        code: stagedBlock.code ?? '',
        input_schema: stagedBlock.input_schema ?? {},
        is_active: true,
      });
    }
  });

  const sortedCodeBlocks = [...mergedCodeBlocks].sort(
    (a, b) => (b?.is_active === true ? 1 : 0) - (a?.is_active === true ? 1 : 0),
  );

  // Ensure selection stays valid when the blocks array changes (e.g., detach)
  useEffect(() => {
    if (sortedCodeBlocks.length === 0) return;

    // Clamp invalid index
    if (selectedBlockIndex >= sortedCodeBlocks.length) {
      setSelectedBlockIndex(Math.max(0, sortedCodeBlocks.length - 1));
    }

    // If the active name no longer exists, fall back to the current index
    if (activeBlockName && !sortedCodeBlocks.some((b) => b.name === activeBlockName)) {
      const fallback =
        sortedCodeBlocks[Math.min(selectedBlockIndex, sortedCodeBlocks.length - 1)] ||
        sortedCodeBlocks[0];
      if (fallback) {
        setActiveBlockName(fallback.name);
        try {
          localStorage.setItem('activeCodeBlockName', fallback.name);
        } catch {}
      }
    }
  }, [sortedCodeBlocks, selectedBlockIndex, activeBlockName]);

  // Initialize activeBlockName from localStorage on first load
  useEffect(() => {
    if (mergedCodeBlocks?.length > 0 && !activeBlockName) {
      const persisted = localStorage.getItem('activeCodeBlockName');
      if (persisted) {
        setActiveBlockName(persisted);
      }
    }
  }, [mergedCodeBlocks.length, activeBlockName]);

  // Find current block by name if we have an active block name, otherwise use a clamped index
  const safeIndex = Math.min(selectedBlockIndex, Math.max(0, sortedCodeBlocks.length - 1));
  let currentBlock = activeBlockName
    ? sortedCodeBlocks.find((block) => block.name === activeBlockName) ||
      sortedCodeBlocks[safeIndex] ||
      null
    : sortedCodeBlocks[safeIndex] || null;

  // If persisted block doesn't exist, fall back to first active block (only on initial load)
  const [hasInitialized, setHasInitialized] = useState(false);
  useEffect(() => {
    if (!hasInitialized && activeBlockName && !currentBlock && sortedCodeBlocks?.length > 0) {
      const firstActive = sortedCodeBlocks.find((block) => block.is_active) || sortedCodeBlocks[0];
      if (firstActive) {
        setActiveBlockName(firstActive.name);
        const newIndex = sortedCodeBlocks.findIndex((block) => block.name === firstActive.name);
        if (newIndex !== -1) {
          setSelectedBlockIndex(newIndex);
        }
      }
      setHasInitialized(true);
    }
  }, [activeBlockName, currentBlock, sortedCodeBlocks, hasInitialized]);

  // Persist activeBlockName to localStorage when it changes
  useEffect(() => {
    if (activeBlockName) {
      localStorage.setItem('activeCodeBlockName', activeBlockName);
    }
  }, [activeBlockName]);

  // Sync selectedBlockIndex with activeBlockName when it changes
  useEffect(() => {
    if (activeBlockName && sortedCodeBlocks.length > 0) {
      const newIndex = sortedCodeBlocks.findIndex((block) => block.name === activeBlockName);
      if (newIndex !== -1 && newIndex !== selectedBlockIndex) {
        setSelectedBlockIndex(newIndex);
      }
    }
  }, [activeBlockName, sortedCodeBlocks, selectedBlockIndex]);

  const stagedBlock = currentBlock ? stagedBlocks[currentBlock.name] : undefined;
  const isSingleBlock = mergedCodeBlocks.length <= 1;

  const runCodeBlockMutation = useRunCodeBlock();
  const [isAttachDialogOpen, setIsAttachDialogOpen] = useState(false);
  const [attachInitialTemplateId, setAttachInitialTemplateId] = useState<string | null>(null);

  // Memoize the update function to prevent recreation on each render
  const updateSelectedAgent = useCallback(
    (updater: (prev: typeof selectedAgent) => typeof selectedAgent | undefined) => {
      if (isUpdatingRef.current) return;

      isUpdatingRef.current = true;
      setSelectedAgent((prev) => {
        const result = updater(prev);
        // Reset the flag after the update
        setTimeout(() => {
          isUpdatingRef.current = false;
        }, 0);
        // If result is undefined, return the previous state
        return result === undefined ? prev : result;
      });
    },
    [setSelectedAgent],
  );

  const handleAddBlock = useCallback(() => {
    updateSelectedAgent((prev) => {
      if (!prev) return prev;

      const codeBlocks = prev.executable_code_blocks ?? [];

      // Generate a unique name that doesn't conflict with existing blocks
      const generateUniqueName = () => {
        let counter = codeBlocks.length + 1;
        let name = `code_block_${counter}`;

        // Keep incrementing until we find a unique name
        while (codeBlocks.some((block) => block.name === name)) {
          counter++;
          name = `code_block_${counter}`;
        }

        return name;
      };

      const newBlock: ExecutableCode = {
        name: generateUniqueName(),
        description: '',
        code: DEFAULT_CODE_BLOCK_CODE_TEMPLATE,
        input_schema: DEFAULT_JSON_SCHEMA_TEMPLATE,
        is_active: true,
      };
      const newBlocks = [...codeBlocks, newBlock];

      // Schedule updating the selected index after the state update
      setTimeout(() => {
        // Find the index of the newly-created block **after** the same sorting logic
        const sorted = [...newBlocks].sort(
          (a, b) => (b?.is_active === true ? 1 : 0) - (a?.is_active === true ? 1 : 0),
        );
        const newIdx = sorted.findIndex((b) => b.name === newBlock.name);
        if (newIdx !== -1) {
          setSelectedBlockIndex(newIdx);
          setActiveBlockName(newBlock.name);
          // Persist to localStorage immediately
          localStorage.setItem('activeCodeBlockName', newBlock.name);
        }
      }, 0);

      return {
        ...prev,
        executable_code_blocks: newBlocks,
      };
    });
  }, [updateSelectedAgent]);

  const handleRemoveBlock = useCallback(
    (index: number) => {
      updateSelectedAgent((prev) => {
        if (!prev) return prev;

        const codeBlocks = prev.executable_code_blocks ?? [];
        const newBlocks = [...codeBlocks];
        const originalIndex = codeBlocks.findIndex((b) => b.name === sortedCodeBlocks[index].name);
        if (originalIndex === -1) return prev;

        newBlocks.splice(originalIndex, 1);

        // Schedule updating the selected index after the state update
        setTimeout(() => {
          if (index >= newBlocks.length) {
            setSelectedBlockIndex(Math.max(0, newBlocks.length - 1));
          }
        }, 0);

        return {
          ...prev,
          executable_code_blocks: newBlocks,
        };
      });
    },
    [updateSelectedAgent, sortedCodeBlocks],
  );

  const handleBlockChange = useCallback(
    (index: number, field: keyof ExecutableCode, value: any) => {
      // Prevent using reserved names
      if (field === 'name' && value === 'initialization_code') {
        return; // Skip the update if trying to use reserved name
      }

      if (field === 'name' && value === 'post_conversation_code') {
        return; // Skip the update if trying to use reserved name
      }

      updateSelectedAgent((prev) => {
        if (!prev) return prev;

        const codeBlocks = prev.executable_code_blocks ?? [];
        const newBlocks = [...codeBlocks];

        if (!currentBlock) return prev;

        const originalIndex = codeBlocks.findIndex((b) => b.name === currentBlock.name);

        if (originalIndex === -1) return prev;

        // Read current value from state for comparison (not from potentially stale currentBlock)
        // This ensures we're comparing against the actual current state, not a stale closure
        const currentValue = codeBlocks[originalIndex][field];

        // Skip update if the value hasn't changed (except for is_active which always updates)
        if (field !== 'is_active') {
          if (
            typeof currentValue === 'object' &&
            currentValue !== null &&
            typeof value === 'object' &&
            value !== null
          ) {
            if (JSON.stringify(currentValue) === JSON.stringify(value)) {
              return prev; // Skip if objects are equal
            }
          } else if (currentValue === value) {
            return prev; // Skip if primitive values are equal
          }
        }

        newBlocks[originalIndex] = {
          ...newBlocks[originalIndex],
          [field]: value,
        };

        return {
          ...prev,
          executable_code_blocks: newBlocks,
        };
      });
    },
    [currentBlock, updateSelectedAgent],
  );

  const handleActiveChange = useCallback(
    (checked: boolean) => {
      handleBlockChange(selectedBlockIndex, 'is_active', checked);
    },
    [handleBlockChange, selectedBlockIndex],
  );

  // Use callbacks for selection changes to avoid race conditions
  const handleSelectBlock = useCallback(
    (idx: number) => {
      // First, make sure any pending changes to the current block are saved
      if (currentBlock) {
        // Force synchronous update to save current changes before switching
        updateSelectedAgent((prev) => {
          if (!prev) return prev;
          return { ...prev }; // Return a new object to ensure state is updated
        });
      }

      // Then set the new selected index and update active block name
      setSelectedBlockIndex(idx);
      const newBlock = sortedCodeBlocks[idx];
      if (newBlock) {
        setActiveBlockName(newBlock.name);
        setHasInitialized(true); // Mark as initialized when manually selecting
        // Persist to localStorage immediately
        localStorage.setItem('activeCodeBlockName', newBlock.name);
      }
    },
    [currentBlock, updateSelectedAgent, sortedCodeBlocks],
  );

  // Create a function to open the delete dialog
  const handleOpenDeleteDialog = useCallback((index: number) => {
    setBlockToDelete(index);
    setIsDeleteDialogOpen(true);
  }, []);

  // Create a function to confirm deletion
  const handleConfirmDelete = useCallback(() => {
    if (blockToDelete !== null) {
      handleRemoveBlock(blockToDelete);
      setIsDeleteDialogOpen(false);
      setBlockToDelete(null);
    }
  }, [blockToDelete, handleRemoveBlock]);

  const [isTestDialogOpen, setIsTestDialogOpen] = useState(false);

  // Ref for measuring text width
  const measureRef = useRef<HTMLSpanElement>(null);
  const [inputWidth, setInputWidth] = useState('20ch');

  // Update input width based on actual text measurement
  useEffect(() => {
    if (measureRef.current && currentBlock?.name) {
      const textWidth = measureRef.current.offsetWidth;
      setInputWidth(`${Math.max(textWidth + 10, 150)}px`); // Add 10px padding
    } else {
      setInputWidth('200px'); // Default width for placeholder
    }
  }, [currentBlock?.name]);

  // Handle diff resolution for code blocks (merge staged code & schema)
  const handleDiffResolved = useCallback(
    (field: 'code' | 'input_schema') => (final: string) => {
      if (!currentBlock) return;

      // Parse value if resolving schema
      let value: any = final;
      if (field === 'input_schema') {
        try {
          value = JSON.parse(final.trim());
        } catch (err) {
          return; // Do not update if schema is invalid JSON
        }
      }

      updateSelectedAgent((prev) => {
        if (!prev) return prev;

        const blocks = prev.executable_code_blocks ?? [];

        // Update only the specific field being resolved
        const newBlocks = blocks.map((b) =>
          b.name === currentBlock.name ? { ...b, [field]: value } : b,
        );

        // Remove only the specific field from staged_changes
        const tmpDiffs = { ...(prev.staged_changes?.code_block || {}) } as Record<string, any>;
        if (tmpDiffs[currentBlock.name]) {
          const blockDiff = { ...tmpDiffs[currentBlock.name] };
          delete blockDiff[field];

          // If no fields left in this block, remove the entire block entry
          if (Object.keys(blockDiff).length === 0) {
            delete tmpDiffs[currentBlock.name];
          } else {
            tmpDiffs[currentBlock.name] = blockDiff;
          }
        }

        const cleaned = Object.keys(tmpDiffs).length ? tmpDiffs : undefined;

        const result = {
          ...prev,
          executable_code_blocks: newBlocks,
          staged_changes: {
            ...prev.staged_changes,
            code_block: cleaned as any,
          },
        } as any;

        return result;
      });
    },
    [updateSelectedAgent, currentBlock],
  );

  // Unified handler for code or input_schema changes
  const handleContentChange = useCallback(
    (field: 'code' | 'input_schema', raw: string) => {
      if (!currentBlock) return;

      // Parse value if editing schema
      let value: any = raw;
      if (field === 'input_schema') {
        try {
          value = JSON.parse(raw.trim());
        } catch (err) {
          return;
        }
      }

      const hasStaged = stagedBlock && stagedBlock[field];

      if (hasStaged) {
        const existing = stagedBlocks[currentBlock.name] || {};
        const draft = { ...existing, [field]: value };

        updateSelectedAgent((prev) => {
          if (!prev) return prev;
          const result = {
            ...prev,
            staged_changes: {
              ...prev.staged_changes,
              code_block: {
                ...(prev.staged_changes?.code_block || {}),
                [currentBlock.name]: draft,
              },
            },
          } as any;
          return result;
        });
      } else {
        handleBlockChange(selectedBlockIndex, field, value);
      }
    },
    [currentBlock, stagedBlock, updateSelectedAgent, handleBlockChange, selectedBlockIndex],
  );

  return (
    <div className="flex flex-col h-screen w-full">
      <div className="h-[calc(100vh-134px)] overflow-hidden flex flex-col mt-1">
        {sortedCodeBlocks.length === 0 && (
          <div>
            <Heading5
              subheader={
                'Give agent real-time context and update global variables with custom code or APIs.'
              }
              isBorder={true}
            >
              Shared code
            </Heading5>
          </div>
        )}

        {sortedCodeBlocks.length > 0 && currentBlock ? (
          <div className="flex flex-col h-full flex-grow">
            {/* Name and Description styled like api-tab */}
            <div className="h-16">
              <div className="relative flex items-center">
                <div className="flex items-center flex-1 overflow-visible">
                  {/* Hidden measuring element */}
                  <span
                    ref={measureRef}
                    className="absolute invisible text-lg font-inherit"
                    style={{ whiteSpace: 'pre' }}
                  >
                    {currentBlock.name || ''}
                  </span>

                  <input
                    value={currentBlock.name}
                    onChange={(e) => handleBlockChange(selectedBlockIndex, 'name', e.target.value)}
                    placeholder="Name your shared code here..."
                    className={cn(
                      `text-lg bg-transparent border-none outline-none p-0 h-auto font-inherit`,
                      !currentBlock.name
                        ? 'text-primary'
                        : !isSnakeCase(currentBlock.name) ||
                            currentBlock.name === 'initialization_code' ||
                            currentBlock.name === 'post_conversation_code'
                          ? 'text-red-500'
                          : 'text-primary',
                    )}
                    style={{ width: inputWidth }}
                    disabled={
                      isAgentDisabled ||
                      selectedAgent?.executable_code_block_refs?.some(
                        (r) => r.template_name === currentBlock.name,
                      )
                    }
                  />
                  {currentBlock?.name && (
                    <span className="text-xs whitespace-nowrap ml-2 flex-shrink-0">
                      {currentBlock.name === 'initialization_code' ||
                      currentBlock.name === 'post_conversation_code' ? (
                        <span className="text-red-500">✕ Reserved name</span>
                      ) : isSnakeCase(currentBlock.name) ? (
                        <span className="text-green-500">✓ snake_case</span>
                      ) : (
                        <span className="text-red-500">✕ snake_case</span>
                      )}
                    </span>
                  )}
                </div>
                <div className="flex items-center gap-2 ml-auto">
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={handleAddBlock}
                    className="gap-1 w-24"
                    disabled={isAgentDisabled}
                  >
                    <Plus className="h-4 w-4" />
                    Add Block
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => setIsAttachDialogOpen(true)}
                    className="gap-1 w-40"
                    disabled={isAgentDisabled}
                  >
                    <Code2 className="h-4 w-4" />
                    Attach from Library
                  </Button>
                  {!isSingleBlock && (
                    <DropdownMenu>
                      <DropdownMenuTrigger asChild>
                        <Button
                          variant="outline"
                          size="sm"
                          className="gap-1 w-36 flex items-center"
                        >
                          <span className="truncate overflow-hidden">
                            {currentBlock?.name || 'Select block'}
                          </span>
                          <ChevronDown className="h-4 w-4 flex-shrink-0" />
                        </Button>
                      </DropdownMenuTrigger>
                      <DropdownMenuContent align="end">
                        {sortedCodeBlocks.map((block, idx) => (
                          <DropdownMenuItem
                            key={idx}
                            onClick={() => handleSelectBlock(idx)}
                            className={!block.is_active ? 'opacity-50 cursor-default' : ''}
                          >
                            {block.name}{' '}
                            {!block.is_active && <span className="ml-2 text-xs">(disabled)</span>}
                          </DropdownMenuItem>
                        ))}
                      </DropdownMenuContent>
                    </DropdownMenu>
                  )}
                </div>
              </div>
              <Textarea
                value={currentBlock.description}
                onChange={(e) =>
                  handleBlockChange(selectedBlockIndex, 'description', e.target.value)
                }
                maxLength={200}
                placeholder="Give your shared code a description here..."
                className={`bg-transparent border-none resize-none focus-visible:ring-0 focus-visible:ring-offset-0 p-0 pr-4 mt-2 w-full overflow-hidden ${
                  currentBlock.description ? 'text-primary' : 'text-placeholder'
                }`}
                disabled={isAgentDisabled}
              />
            </div>

            {/* Attached shared code (like PCC) */}
            {(() => {
              const refs = selectedAgent?.executable_code_block_refs;
              const att = refs?.find((r) => r.template_name === currentBlock?.name);
              if (!att) return null;
              return (
                <div className="px-4 mt-3">
                  <div className="border border-border rounded-md p-3 bg-muted/40">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="px-2 py-0.5 text-xs rounded-full bg-primary/10 text-primary border border-primary/30">
                          Using library code
                        </span>
                        <span className="text-sm text-foreground/80">{att.template_name}</span>
                        <span className="text-sm text-foreground/60">v{att.version}</span>
                        {att.status && (
                          <span
                            className={`px-2 py-0.5 text-xs rounded-full border ${att.status === 'published' ? 'bg-emerald-50 text-emerald-700 border-emerald-200' : att.status === 'draft' ? 'bg-amber-50 text-amber-700 border-amber-200' : 'bg-muted text-foreground/70 border-border'}`}
                          >
                            {att.status}
                          </span>
                        )}
                      </div>
                      <div className="flex items-center gap-2">
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => router.push(`/code_blocks/${att.template_id}`)}
                        >
                          View Template
                        </Button>
                        <Button
                          variant="secondary"
                          size="sm"
                          disabled={isAgentDisabled}
                          onClick={() => {
                            setAttachInitialTemplateId(att.template_id);
                            setIsAttachDialogOpen(true);
                          }}
                        >
                          Change Attached Code
                        </Button>
                        <Button
                          variant="outline"
                          size="sm"
                          disabled={isAgentDisabled || !accessToken || !selectedAgent?.id}
                          onClick={async () => {
                            try {
                              const updated = await pullLatestExecutableBlock(
                                accessToken!,
                                selectedAgent!.id,
                                att.id,
                              );
                              setSelectedAgent(updated);
                              if (updated.executable_block_pull_latest) {
                                toast.success('Updated to latest code version');
                              } else {
                                toast.info('Already on latest version');
                              }
                            } catch (e: any) {
                              toast.error(e?.message || 'Failed to pull latest');
                            }
                          }}
                        >
                          Fetch Latest
                        </Button>
                        <Button
                          variant="destructive"
                          size="sm"
                          disabled={isAgentDisabled || !accessToken || !selectedAgent?.id}
                          onClick={async () => {
                            try {
                              const updated = await detachExecutableBlockRef(
                                accessToken!,
                                selectedAgent!.id,
                                att.id,
                              );
                              setSelectedAgent(updated);
                              toast.success('Detached code');
                            } catch (e: any) {
                              toast.error(e?.message || 'Failed to detach code');
                            }
                          }}
                        >
                          Detach Code
                        </Button>
                      </div>
                    </div>
                    {(att.created_by_name || att.created_at) && (
                      <div className="mt-2 text-xs text-foreground/60">
                        {att.created_by_name && <>Created by {att.created_by_name} </>}
                        {att.created_at && <>on {formatDate(att.created_at)}</>}
                      </div>
                    )}
                  </div>
                </div>
              );
            })()}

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
                        value="global-variables"
                        className="text-primary data-[state=active]:border-b-2 data-[state=active]:border-primary data-[state=active]:text-primary data-[state=active]:shadow-none bg-transparent px-1 rounded-none"
                      >
                        Global variables
                      </TabsTrigger>
                    </TabsList>
                  </div>

                  <div className="flex items-center gap-2 mb-2">
                    <SwitchText
                      key={`switch-${selectedBlockIndex}`}
                      checked={currentBlock?.is_active ?? false}
                      onCheckedChange={handleActiveChange}
                      disabled={
                        isAgentDisabled ||
                        // Disable per-agent toggle when this block is attached from shared library
                        selectedAgent?.executable_code_block_refs?.some(
                          (r) => r.template_name === currentBlock?.name,
                        )
                      }
                    />
                  </div>
                </div>

                <div className="h-[calc(100vh-260px)] overflow-hidden">
                  <TabsContent value="code" className="h-full mt-0">
                    <CodeEditor
                      key={currentBlock.name}
                      original={stagedBlock?.code !== undefined ? currentBlock.code : undefined}
                      value={stagedBlock?.code ?? currentBlock.code}
                      onChange={(val) => handleContentChange('code', val)}
                      disabled={
                        isAgentDisabled ||
                        selectedAgent?.executable_code_block_refs?.some(
                          (r) => r.template_name === currentBlock?.name,
                        )
                      }
                      onDiffResolved={handleDiffResolved('code')}
                      language="python"
                      placeholder="Enter your Python code here..."
                    />
                  </TabsContent>

                  <TabsContent value="input-schema" className="h-full mt-0">
                    <div className="h-full w-full">
                      <CodeEditor
                        key={currentBlock.name}
                        original={
                          stagedBlock?.input_schema !== undefined
                            ? JSON.stringify(currentBlock.input_schema, null, 2)
                            : undefined
                        }
                        value={JSON.stringify(
                          stagedBlock?.input_schema ?? currentBlock.input_schema,
                          null,
                          2,
                        )}
                        disabled={
                          isAgentDisabled ||
                          selectedAgent?.executable_code_block_refs?.some(
                            (r) => r.template_name === currentBlock?.name,
                          )
                        }
                        onChange={(val) => handleContentChange('input_schema', val)}
                        onDiffResolved={handleDiffResolved('input_schema')}
                        language="json"
                        placeholder="Enter your JSON schema here..."
                      />
                    </div>
                  </TabsContent>

                  <TabsContent value="actions" className="h-full mt-0">
                    <ActionsReferenceList />
                  </TabsContent>

                  <TabsContent value="global-variables" className="h-full mt-0">
                    <div className="h-full w-full overflow-auto">
                      {selectedAgent?.variable_store_schema ? (
                        (() => {
                          try {
                            // Check if it's valid JSON by stringifying and parsing
                            const validJson =
                              typeof selectedAgent.variable_store_schema === 'object'
                                ? selectedAgent.variable_store_schema
                                : JSON.parse(selectedAgent.variable_store_schema as string);

                            return (
                              <div className="mt-2">
                                <pre className=" rounded-md text-primary text-xs overflow-auto h-full">
                                  {JSON.stringify(validJson, null, 2)}
                                </pre>
                              </div>
                            );
                          } catch (e) {
                            // If parsing fails, show warning
                            return (
                              <div className="flex flex-col items-center justify-center h-full gap-4">
                                <p className="text-amber-500">
                                  Invalid global variables schema format
                                </p>
                              </div>
                            );
                          }
                        })()
                      ) : (
                        <div className="flex flex-col items-center justify-center h-full gap-4">
                          <p className="text-muted-foreground">
                            No global variables schema defined
                          </p>
                        </div>
                      )}
                    </div>
                  </TabsContent>
                </div>
              </Tabs>
            </div>
          </div>
        ) : (
          <div className="flex justify-center items-center p-8 h-full">
            <EmptyCard
              icon={Code2}
              header="You don't have any shared code yet"
              description={`When configured properly, shared code lets you programmatically:\n\n- Make asynchronous API calls\n- Run custom code in the cloud\n- Process, store, and manage a JSON response`}
              buttons={[
                {
                  label: 'Create shared code',
                  onClick: handleAddBlock,
                  variant: 'default',
                  icon: Plus,
                  disabled: isAgentDisabled,
                },
              ]}
            />
          </div>
        )}
      </div>

      {/* Footer controls */}
      {sortedCodeBlocks.length > 0 && (
        <div className="h-[54px] bg-background border-t border-border px-4 py-3 flex items-center justify-between z-10">
          <div className="flex items-center gap-2 w-[30%]">
            <Button
              variant="default"
              size="sm"
              onClick={() => setIsTestDialogOpen((prevState) => !prevState)}
              disabled={isAgentDisabled || !currentBlock?.is_active}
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
          <div className="flex items-center gap-2 w-[30%] justify-end">
            <div className="flex items-center gap-2 mr-4">
              <label className="text-sm text-muted-foreground whitespace-nowrap">
                Timeout (ms)
              </label>
              <Input
                type="number"
                min={0}
                step={1}
                value={currentBlock?.timeout_ms ?? ''}
                onChange={(e) => {
                  const val = e.target.value;
                  const parsed = val === '' ? undefined : Math.max(0, Math.floor(Number(val)));
                  handleBlockChange(selectedBlockIndex, 'timeout_ms', parsed);
                }}
                placeholder="3000"
                className="w-20 h-7"
                disabled={
                  isAgentDisabled ||
                  selectedAgent?.executable_code_block_refs?.some(
                    (r) => r.template_name === currentBlock?.name,
                  )
                }
              />
            </div>
            {selectedAgent?.executable_code_block_refs?.some(
              (r) => r.template_name === currentBlock?.name,
            ) ? (
              <></>
            ) : (
              <Button
                variant="ghost"
                size="sm"
                className="gap-1 text-secondary hover:text-destructive"
                onClick={() => handleOpenDeleteDialog(selectedBlockIndex)}
                disabled={isAgentDisabled}
              >
                <Trash2 className="h-4 w-4" />
                Delete
              </Button>
            )}
          </div>
        </div>
      )}

      {/* Test Dialog */}
      <TestCodeBlockDialog
        open={isTestDialogOpen}
        onOpenChange={setIsTestDialogOpen}
        currentBlock={currentBlock}
        selectedAgent={selectedAgent}
        runCodeBlockMutation={runCodeBlockMutation}
      />

      {/* Attach Executable Block Dialog */}
      <AttachExecutableBlockRefDialog
        open={isAttachDialogOpen}
        onOpenChange={setIsAttachDialogOpen}
        initialTemplateId={attachInitialTemplateId}
      />

      {/* Delete Confirmation Dialog */}
      <Dialog open={isDeleteDialogOpen} onOpenChange={setIsDeleteDialogOpen}>
        <DialogContent className="sm:max-w-[425px]">
          <DialogHeader>
            <DialogTitle>Delete shared code</DialogTitle>
            <DialogDescription>
              Are you sure you want to delete this shared code? This action cannot be undone.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter className="mt-4">
            <Button
              variant="outline"
              size="sm"
              onClick={() => setIsDeleteDialogOpen(false)}
              disabled={isAgentDisabled}
            >
              Cancel
            </Button>
            <Button
              variant="destructive"
              size="sm"
              onClick={handleConfirmDelete}
              disabled={isAgentDisabled}
            >
              Delete
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
};

export default CodeBlockEditor;
