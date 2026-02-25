'use client';

import React, { useEffect, useState, useRef, useMemo } from 'react';
import { cn } from '@/lib/utils';
import {
  SuggestionMenuController,
  useCreateBlockNote,
  FormattingToolbarController,
  FormattingToolbar,
  BlockTypeSelect,
  BasicTextStyleButton,
  NestBlockButton,
  UnnestBlockButton,
} from '@blocknote/react';
import { BlockNoteView } from '@blocknote/mantine';
import '@blocknote/core/style.css';
import '@blocknote/mantine/style.css';
import { filterSuggestionItems, getDefaultSlashMenuItems } from '@blocknote/core';
import { History } from '@tiptap/extension-history';
import {
  appSchema,
  getCommentSlashMenuItem,
  setupCommentNavigation,
  getCreateCodeBlockMenuItem,
  type AppBlockNoteEditor,
  type AppBlock,
  type AppPartialBlock,
} from '@/lib/blocknote/schema';
import { getAllActions } from '@/app/(dashboard)/agents/utils/getAvailableActions';
import { ensureMinimumBlocks } from './utils/ensureMinimumBlocks';
import './styles.css';
import { getIconForFormatting } from './components/SlashMenu';
import { getMentionMenuItems } from './components/MentionMenu';
import { calculateAvailableHeight } from './utils/calculateAvailableHeight';
import { Hash, Heading1, Heading2, Heading3, List, ListOrdered, Text } from 'lucide-react';
import { useAtom, useAtomValue } from 'jotai';
import { activeFileAtom, selectedAgentAtom } from '@/jotai/agents';
import { ContradictionWarning } from './components/ContradictionWarning';
import { DiffWarning } from './components/DiffWarning';
import { goToBlockById } from '@/lib/blocknote/goToBlockById';
import { PersistentSideMenu } from './components/PersistentSideMenu';
import { SelectionTestCaseButton } from './components/SelectionTestCaseButton';
import useIsUserInGiga from '@/hooks/auth/useIsGigaEmployee';
import { CreateCodeBlockDialog } from './components/CreateCodeBlockDialog';
import { usePasteFilter } from './hooks/usePasteFilter';
import { getBlockNoteTheme } from '@/components/theme';

// Average height of a single row in the editor in pixels
const AVERAGE_ROW_HEIGHT = 24; // Adjust based on your font size and line height

interface BlockNoteEditorProps {
  value: AppPartialBlock[];
  onChange: (value: AppPartialBlock[]) => void;
  minHeight?: string;
  className?: string;
  disabled?: boolean;
  autoFocus?: boolean;
  id?: string;
  name?: string;
  required?: boolean;
  minRows?: number; // Manually set minimum number of rows
  headerHeight?: number; // Height of fixed header to account for
  mentionsList?: string[];
  availableActions?: string[]; // Add this new prop for available actions
  allowCreateCodeBlock?: boolean; // Show create code block entry in slash menu
  allowTestCaseGeneration?: boolean; // Show generate test case button in toolbar
}

const BlockNoteEditor: React.FC<BlockNoteEditorProps> = ({
  value,
  onChange,
  minHeight = '150px',
  className = '',
  disabled = false,
  autoFocus = true,
  id,
  minRows,
  headerHeight = 0,
  mentionsList,
  availableActions = [], // Default to empty array
  allowCreateCodeBlock = true,
  allowTestCaseGeneration = true,
}) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [calculatedMinRows, setCalculatedMinRows] = useState(minRows || 5);
  const [windowHeight, setWindowHeight] = useState(
    typeof window !== 'undefined' ? window.innerHeight : 0,
  );
  const [activeFile] = useAtom(activeFileAtom);
  const selectedAgent = useAtomValue(selectedAgentAtom);
  const isGigaEmployee = useIsUserInGiga();
  const blockNoteTheme = useMemo(() => getBlockNoteTheme(false), []);

  const [isCreateCodeBlockDialogOpen, setIsCreateCodeBlockDialogOpen] = useState(false);

  // Handler for when a code block is created
  const handleCodeBlockCreated = (codeBlockName: string) => {
    // Insert the newly created code block as an action inline content
    if (editor) {
      editor.insertInlineContent([
        {
          type: 'action',
          props: {
            actionName: codeBlockName,
          },
        },
        ' ', // Add a space after the action
      ]);
    }
  };

  // Refs for tracking initial mount and guarding programmatic updates
  const isFirstChangeRef = useRef(true);
  const ignoreNextChangeRef = useRef(false);

  // Initialize the editor with properly typed schema
  const editor: AppBlockNoteEditor = useCreateBlockNote({
    schema: appSchema,
    initialContent: ensureMinimumBlocks([], calculatedMinRows),
    placeholders: {
      // We override the empty document placeholder
      emptyDocument: 'Start typing..',
      // We override the default placeholder
      default: "Enter text, type '/' for APIs and formatting, or type '@' for variables",
    },
    sideMenuDetection: 'editor',
    trailingBlock: false,
    _tiptapOptions: {
      extensions: [History.configure({ newGroupDelay: 100 })],
    },
  });

  // One-time initial sync from value into the editor; after that BlockNote is source of truth to avoid cursor jumps and slash-menu flicker.
  useEffect(() => {
    if (!editor || !editor.document) {
      return;
    }

    try {
      // Only run this once per editor instance.
      if (!isFirstChangeRef.current) {
        return;
      }

      // Wait until we actually have some initial content; if value is empty, keep BlockNote's initialContent.
      if (!Array.isArray(value) || value.length === 0) {
        return;
      }

      const blocks = ensureMinimumBlocks(value, calculatedMinRows);

      // Normalize props for each block without mutating the original objects.
      blocks.forEach((block) => {
        block.props = {
          ...(block.props || {}),
        };
      });

      // Programmatic update: prevent the resulting onChange from looping back.
      ignoreNextChangeRef.current = true;

      // Exclude from undo history — this is a programmatic load, not a user edit.
      editor.transact((tr) => {
        tr.setMeta('addToHistory', false);
        editor.replaceBlocks(editor.document, blocks);
      });

      isFirstChangeRef.current = false;

      // Reset the ignore flag after a short delay
      setTimeout(() => {
        ignoreNextChangeRef.current = false;
      }, 100);
    } catch (error) {
      console.error('Error processing content:', error);
    }
  }, [value, editor, calculatedMinRows]);

  // Set up resize listener to handle screen height changes
  useEffect(() => {
    const handleResize = () => {
      setWindowHeight(window.innerHeight);
    };

    window.addEventListener('resize', handleResize);
    return () => {
      window.removeEventListener('resize', handleResize);
    };
  }, []);

  // Calculate minimum rows based on container height and available screen space
  useEffect(() => {
    if (containerRef.current) {
      // If minRows is explicitly provided, use that
      if (minRows !== undefined) {
        setCalculatedMinRows(minRows);
        return;
      }

      // Calculate available height (viewport height minus fixed elements)
      const availableHeight = calculateAvailableHeight(headerHeight);

      // Get the container's computed style to account for padding/borders
      const containerStyle = window.getComputedStyle(containerRef.current);
      const paddingTop = parseInt(containerStyle.paddingTop, 10) || 0;
      const paddingBottom = parseInt(containerStyle.paddingBottom, 10) || 0;
      const borderTop = parseInt(containerStyle.borderTopWidth, 10) || 0;
      const borderBottom = parseInt(containerStyle.borderBottomWidth, 10) || 0;

      // Calculate usable height for content (no maxHeight cap)
      const usableHeight = availableHeight - paddingTop - paddingBottom - borderTop - borderBottom;

      // Calculate how many rows would fit
      const rowsThatFit = Math.floor(usableHeight / AVERAGE_ROW_HEIGHT);

      // Ensure at least 3 rows minimum even for very small containers
      const newMinRows = Math.max(rowsThatFit, 3);

      if (newMinRows !== calculatedMinRows) {
        setCalculatedMinRows(newMinRows);
      }
    }
  }, [minHeight, minRows, windowHeight, headerHeight, calculatedMinRows]);

  // Effect to monitor the number of blocks and ensure minimum while preserving cursor position.
  useEffect(() => {
    if (editor && editor.document) {
      const currentBlocks = editor.document;
      const previousPosition = editor.getTextCursorPosition();
      let didAdjustBlocks = false;

      if (currentBlocks.length < calculatedMinRows) {
        // Add empty blocks as needed
        const blocksToAdd = calculatedMinRows - currentBlocks.length;
        const newBlocks = [...Array(blocksToAdd)].map(() => ({
          type: 'paragraph' as const,
          content: '',
        }));

        // Append new blocks without triggering the onChange callback
        ignoreNextChangeRef.current = true;
        // Exclude from undo history — min-rows enforcement is not a user edit.
        editor.transact((tr) => {
          tr.setMeta('addToHistory', false);
          editor.insertBlocks(newBlocks, editor.document[editor.document.length - 1], 'after');
        });
        didAdjustBlocks = true;
        // Reset the ignore flag after a microtask to ensure the onChange has been processed
        queueMicrotask(() => {
          ignoreNextChangeRef.current = false;
        });
      } else if (
        currentBlocks.length > calculatedMinRows &&
        currentBlocks.every((block) => {
          const content = Array.isArray(block.content)
            ? block.content.map((c) => ('text' in c ? c.text : '')).join('')
            : block.content || '';
          return content && typeof content === 'string' && content.trim() === '';
        })
      ) {
        // If we have more blocks than required and all blocks are empty, trim down to exactly calculatedMinRows
        // Only remove empty blocks from the end to avoid removing user content

        let emptyBlocksAtEnd = 0;
        for (let i = currentBlocks.length - 1; i >= 0; i--) {
          const block = currentBlocks[i];
          const content = Array.isArray(block.content)
            ? block.content.map((c) => ('text' in c ? c.text : '')).join('')
            : block.content || '';

          if (content && typeof content === 'string' && content.trim() === '') {
            emptyBlocksAtEnd++;
          } else {
            break;
          }
        }

        // Calculate how many blocks to remove
        const extraEmptyBlocks = currentBlocks.length - calculatedMinRows;
        const blocksToRemove = Math.min(emptyBlocksAtEnd, extraEmptyBlocks);

        if (blocksToRemove > 0) {
          // Remove blocks without triggering the onChange callback
          ignoreNextChangeRef.current = true;
          didAdjustBlocks = true;

          // Exclude from undo history — min-rows enforcement is not a user edit.
          editor.transact((tr) => {
            tr.setMeta('addToHistory', false);
            for (let i = 0; i < blocksToRemove; i++) {
              editor.removeBlocks([currentBlocks[currentBlocks.length - 1 - i]]);
            }
          });

          // Reset the ignore flag after a microtask to ensure the onChange has been processed
          queueMicrotask(() => {
            ignoreNextChangeRef.current = false;
          });
        }
      }

      // Best-effort cursor restoration so adding/removing filler blocks doesn't jump the caret to the last block.
      if (didAdjustBlocks && previousPosition?.block) {
        try {
          const stillExists = editor.document?.some((b) => b.id === previousPosition.block.id);
          if (stillExists) {
            editor.setTextCursorPosition(previousPosition.block, 'end');
          }
        } catch (restoreError) {
          console.error('Error restoring cursor position after min-rows adjustment:', restoreError);
        }
      }
    }
  }, [editor?.document?.length, editor, calculatedMinRows]);

  // Add a state to track if any blocks have diff changes
  // const [hasDiffChanges, setHasDiffChanges] = useState(false);

  // Add an effect to check for diff changes
  // useEffect(() => {
  //     if (value && Array.isArray(value)) {
  //         const hasChanges = value.some((block: any) => block.has_diff_changes);
  //         setHasDiffChanges(hasChanges);
  //     }
  // }, [value]);

  // Use our custom hook instead of the inline useEffect
  // useBlockClickHandler(containerRef, editor);

  // Add this useEffect to initialize the comment navigation
  useEffect((): void | (() => void) => {
    if (editor) {
      const cleanup = setupCommentNavigation(editor);
      return cleanup; // This will properly clean up the event listener
    }
  }, [editor]);

  // Use paste filter hook to prevent tables and blockquotes
  usePasteFilter(editor, disabled);

  // Add this useEffect to handle "//" shortcut for comments
  useEffect((): void | (() => void) => {
    if (!editor) return;

    let lastKeyWasSlash = false;

    const handleKeyDown = (event: KeyboardEvent) => {
      // When disabled (view-only mode), don't intercept any keyboard events
      // Let all shortcuts bubble up to app-level handlers
      if (disabled) {
        return;
      }

      // Check if this is a slash
      if (event.key === '/') {
        // If the last key was also a slash, this is a double slash
        if (lastKeyWasSlash) {
          try {
            // Get the current position and block index before removing
            const position = editor.getTextCursorPosition();
            if (!position || !position.block) return;

            // Only handle in paragraph blocks
            if (position.block.type !== 'paragraph') return;

            // Prevent default behavior
            event.preventDefault();
            event.stopPropagation();

            // Get the content WITHOUT both slashes directly from the DOM
            const contentText = '';

            // Find the index of the current block before removing it
            const blocks = editor.document;
            const currentIndex = blocks.findIndex((b) => b.id === position.block.id);

            // First delete the current block
            editor.removeBlocks([position.block]);

            // Then insert a new comment block at the same position
            if (currentIndex === 0) {
              // If it's the first block, insert at the beginning
              editor.insertBlocks(
                [
                  {
                    type: 'comment',
                    content: contentText,
                  },
                ],
                'start',
              );
            } else {
              // Otherwise, insert after the previous block
              const prevBlock = blocks[currentIndex - 1];
              editor.insertBlocks(
                [
                  {
                    type: 'comment',
                    content: contentText,
                  },
                ],
                prevBlock,
                'after',
              );
            }

            // Focus the editor
            setTimeout(() => {
              // Get the updated blocks
              const updatedBlocks = editor.document;

              // If we have a block at the insertion index, focus it
              if (updatedBlocks.length > currentIndex) {
                editor.setTextCursorPosition(updatedBlocks[currentIndex], 'end');
              }
            }, 10);

            // Reset slash tracking
            lastKeyWasSlash = false;
          } catch (err) {
            console.error('Error handling // shortcut:', err);
          }
        } else {
          // First slash
          lastKeyWasSlash = true;
        }
      } else {
        // Not a slash, reset tracking
        lastKeyWasSlash = false;

        if (event.key === 'Enter') {
          try {
            const position = editor.getTextCursorPosition();

            // Check if we're in a comment block
            if (position?.block?.type === 'comment') {
              // Prevent default behavior (paragraph creation)
              event.preventDefault();
              event.stopPropagation();

              // Insert a new comment block
              editor.insertBlocks([{ type: 'comment', content: '' }], position.block, 'after');

              // Move cursor to the new block
              setTimeout(() => {
                const blocks = editor.document;
                const blockIndex = blocks.findIndex((b) => b.id === position.block.id);

                if (blockIndex !== -1 && blockIndex + 1 < blocks.length) {
                  editor.setTextCursorPosition(blocks[blockIndex + 1], 'start');
                }
              }, 10);
            }
          } catch (err) {
            console.error('Error handling Enter in comment block:', err);
          }
        }
      }
    };

    // Get the editor container element
    const editorContainer = document.querySelector('.blocknote-custom-styles');
    if (editorContainer) {
      // Listen for keydown events only on the editor container
      editorContainer.addEventListener('keydown', handleKeyDown as EventListener, true);

      return () => {
        editorContainer.removeEventListener('keydown', handleKeyDown as EventListener, true);
      };
    }
  }, [editor, disabled]);

  // Block global keyboard shortcuts (like Cmd+B for sidebar toggle) when editing
  // This prevents conflicts between editor shortcuts and app-level shortcuts
  // Only active when the editor is editable (not disabled)
  useEffect(() => {
    // When disabled (view-only mode), don't suppress any shortcuts
    if (disabled) {
      return;
    }

    // Whitelist of keys that should always bubble up to app-level handlers
    const allowedKeys = new Set(['k', 'p']); // Cmd+K (copilot), Cmd+P (policy search)

    const handleGlobalKeyDown = (e: KeyboardEvent) => {
      // Check if a modifier key + letter/number is pressed (common shortcut pattern)
      if ((e.metaKey || e.ctrlKey) && e.key.length === 1) {
        // Allow whitelisted keys to bubble up
        if (allowedKeys.has(e.key.toLowerCase())) {
          return;
        }

        const activeElement = document.activeElement;
        if (activeElement && containerRef.current) {
          // Check if focus is inside THIS specific editor instance
          const isInThisEditor = containerRef.current.contains(activeElement);

          if (isInThisEditor) {
            // Stop propagation to prevent global app shortcuts from firing
            // The editor will still handle its own formatting shortcuts
            e.stopImmediatePropagation();
          }
        }
      }
    };

    // TODO: https://linear.app/gigaai/issue/ENG-4637 - Centralize keyboard event management
    window.addEventListener('keydown', handleGlobalKeyDown, { capture: true });

    return () => {
      // TODO: https://linear.app/gigaai/issue/ENG-4637 - Centralize keyboard event management
      window.removeEventListener('keydown', handleGlobalKeyDown, { capture: true });
    };
  }, [disabled]);

  return (
    <div className={cn('relative w-full overflow-hidden', className)} id={id}>
      <div
        ref={containerRef}
        className={cn('w-full rounded-md blocknote-custom-styles')}
        style={{
          minHeight,
          cursor: disabled ? 'not-allowed' : 'auto',
        }}
      >
        {/* Render DiffWarning above the editor */}
        <DiffWarning policyName={activeFile?.file} folder={activeFile?.folder} />
        {/* Render ContradictionWarning above the editor so both scroll together */}
        {(selectedAgent?.policies?.diffs?.length ?? 0) === 0 && selectedAgent?.is_draft && (
          <ContradictionWarning policyName={activeFile?.file} goToBlock={goToBlockById} />
        )}

        {editor ? (
          <BlockNoteView
            formattingToolbar={false}
            editor={editor}
            editable={!disabled}
            comments={true}
            emojiPicker={false}
            slashMenu={false}
            onChange={() => {
              // Skip this change if we're ignoring the next change or if disabled
              if (ignoreNextChangeRef.current) {
                return;
              }

              // Use requestAnimationFrame to defer the onChange to avoid flushSync warnings
              requestAnimationFrame(() => {
                try {
                  let blocks = editor.document;

                  // Ensure minimum blocks so the caller always sees a document that respects the minimum row count.
                  if (blocks.length < calculatedMinRows) {
                    blocks = ensureMinimumBlocks(blocks, calculatedMinRows);
                  }

                  onChange(blocks);
                } catch (err) {
                  console.error('Error in onChange handler:', err);
                }
              });
            }}
            sideMenu={false}
            theme={blockNoteTheme}
          >
            <PersistentSideMenu />
            {/* Mention suggestion menu */}
            {mentionsList && (
              <SuggestionMenuController
                triggerCharacter="@"
                getItems={async (query) =>
                  filterSuggestionItems(getMentionMenuItems(editor, mentionsList), query)
                }
              />
            )}

            {!disabled && (
              <FormattingToolbarController
                formattingToolbar={() => (
                  <FormattingToolbar>
                    <BlockTypeSelect
                      key={'blockTypeSelect'}
                      items={[
                        {
                          name: 'Paragraph',
                          type: 'paragraph',
                          icon: Text,
                          isSelected: (block) => block.type === 'paragraph',
                        },
                        {
                          name: 'Heading 1',
                          type: 'heading',
                          props: { level: 1 },
                          icon: Heading1,
                          isSelected: (block) =>
                            block.type === 'heading' && block.props.level === 1,
                        },
                        {
                          name: 'Heading 2',
                          type: 'heading',
                          props: { level: 2 },
                          icon: Heading2,
                          isSelected: (block) =>
                            block.type === 'heading' && block.props.level === 2,
                        },
                        {
                          name: 'Heading 3',
                          type: 'heading',
                          props: { level: 3 },
                          icon: Heading3,
                          isSelected: (block) =>
                            block.type === 'heading' && block.props.level === 3,
                        },
                        {
                          name: 'Bullet List',
                          type: 'bulletListItem',
                          icon: List,
                          isSelected: (block) => block.type === 'bulletListItem',
                        },
                        {
                          name: 'Numbered List',
                          type: 'numberedListItem',
                          icon: ListOrdered,
                          isSelected: (block) => block.type === 'numberedListItem',
                        },
                        {
                          name: 'Comment',
                          type: 'comment',
                          icon: Hash,
                          isSelected: (block) => block.type === 'comment',
                        },
                      ]}
                    />
                    <BasicTextStyleButton basicTextStyle={'bold'} key={'boldStyleButton'} />
                    <BasicTextStyleButton basicTextStyle={'italic'} key={'italicStyleButton'} />
                    <BasicTextStyleButton
                      basicTextStyle={'underline'}
                      key={'underlineStyleButton'}
                    />
                    <BasicTextStyleButton basicTextStyle={'strike'} key={'strikeStyleButton'} />

                    <NestBlockButton key={'nestBlockButton'} />
                    <UnnestBlockButton key={'unnestBlockButton'} />

                    {isGigaEmployee && allowTestCaseGeneration && (
                      <SelectionTestCaseButton key={'selectionTestCaseButton'} editor={editor} />
                    )}
                  </FormattingToolbar>
                )}
              />
            )}

            <SuggestionMenuController
              triggerCharacter="/"
              getItems={async (query) => {
                // Get default items but filter out Emoji, tables, and blockquotes
                const defaultItems = getDefaultSlashMenuItems(editor)
                  .filter(
                    (item) =>
                      !['Emoji', 'Check List', 'Code Block', 'Quote', 'Table'].includes(item.title),
                  )
                  .map((item) => ({
                    ...item,
                    group: 'Formatting',
                    subtext: '',
                    icon: getIconForFormatting(item.title),
                  }));

                // Create a new array to hold all items
                let allItems: any[] = [];

                // Optionally add "Create code block" button at the top of APIs section
                if (allowCreateCodeBlock) {
                  allItems.push(
                    getCreateCodeBlockMenuItem(() => {
                      setIsCreateCodeBlockDialogOpen(true);
                    }),
                  );
                }

                // Get all actions (both enabled and disabled)
                const allActions = getAllActions(selectedAgent);

                if (allActions && allActions.length > 0) {
                  // Add action items with appropriate groups
                  const actionItems = allActions.map((action) => ({
                    key: 'paragraph' as const,
                    title: action.name,
                    group: action.isEnabled ? 'APIs' : 'Disabled APIs',
                    description: '',
                    icon: (
                      <div
                        style={{
                          width: '18px',
                          height: '18px',
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'center',
                          backgroundColor: 'transparent',
                          color: action.isEnabled
                            ? 'rgba(0, 255, 0, 0.9)'
                            : 'rgba(128, 128, 128, 0.6)',
                          fontSize: '14px',
                          opacity: action.isEnabled ? 1 : 0.6,
                        }}
                      >
                        {(() => {
                          // Get the first letter
                          const firstLetter = action.name.charAt(0).toUpperCase();

                          // Check if there's an underscore
                          const underscoreIndex = action.name.indexOf('_');

                          if (underscoreIndex !== -1 && underscoreIndex + 1 < action.name.length) {
                            // If there's an underscore, get the letter after it
                            const letterAfterUnderscore = action.name
                              .charAt(underscoreIndex + 1)
                              .toUpperCase();
                            return `${firstLetter}${letterAfterUnderscore}`;
                          } else {
                            // Otherwise, just get the first two letters
                            return action.name.substring(0, 2).toUpperCase();
                          }
                        })()}
                      </div>
                    ),
                    onItemClick: () => {
                      // Insert the action as inline content
                      editor.insertInlineContent([
                        {
                          type: 'action',
                          props: {
                            actionName: action.name,
                          },
                        },
                        ' ', // Add a space after the action
                      ]);
                    },
                  }));

                  allItems.push(...actionItems);
                }

                // Add the default formatting items
                allItems.push(...defaultItems);

                // Add the comment slash menu item with the Formatting group last
                allItems.push({
                  ...getCommentSlashMenuItem(editor),
                  group: 'Formatting',
                  description: '',
                  icon: (
                    <div
                      style={{
                        width: '18px',
                        height: '18px',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        backgroundColor: 'transparent',
                        color: 'rgba(255, 105, 180, 0.9)',
                        fontSize: '14px',
                      }}
                    >
                      <span style={{ fontSize: '16px' }}>{'//'}</span>
                    </div>
                  ),
                });

                const filteredItems = filterSuggestionItems(allItems, query);
                return filteredItems;
              }}
            />
          </BlockNoteView>
        ) : (
          <div className="p-4">Loading editor...</div>
        )}
      </div>

      {/* Create Code Block Dialog */}
      {allowCreateCodeBlock && (
        <CreateCodeBlockDialog
          isOpen={isCreateCodeBlockDialogOpen}
          onOpenChange={setIsCreateCodeBlockDialogOpen}
          onCodeBlockCreated={handleCodeBlockCreated}
        />
      )}
    </div>
  );
};

export default BlockNoteEditor;
