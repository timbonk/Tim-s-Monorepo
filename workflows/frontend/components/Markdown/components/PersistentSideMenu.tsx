import { Block } from '@blocknote/core';
import '@blocknote/core/fonts/inter.css';
import '@blocknote/mantine/style.css';
import {
  SideMenu,
  SideMenuProps,
  useBlockNoteEditor,
  useEditorChange,
  useUIElementPositioning,
} from '@blocknote/react';
import { useEffect, useState, useCallback } from 'react';
import { useAtomValue } from 'jotai';
import { ContradictingFactBlockNote, ContradictionResponse } from '@/app/(dashboard)/agents/types';
import { ContradictionMarker } from './ContradictionMarker';
import { selectedAgentAtom } from '@/jotai/agents';
import { AcceptChangeButton } from './AcceptChangeButton';
import { RejectChangeButton } from './RejectChangeButton';
import useIsUserInGiga from '@/hooks/auth/useIsGigaEmployee';
import {
  type AppBlockSchema,
  type AppInlineContentSchema,
  type AppStyleSchema,
} from '@/lib/blocknote/schema';

// Custom hook that returns the DOMRect of each block in the editor. We use it
// later to create a side menu next to each block.
const useBlockDOMRects = () => {
  const editor = useBlockNoteEditor<AppBlockSchema, AppInlineContentSchema, AppStyleSchema>();

  // DOMRect of each block in the editor.
  const [blockDOMRects, setBlockDOMRects] = useState(
    new Map<Block<AppBlockSchema, AppInlineContentSchema, AppStyleSchema>, DOMRect>(),
  );

  // Function to update block DOMRects
  const updateBlockDOMRects = useCallback(() => {
    const newBlockDOMRects = new Map<
      Block<AppBlockSchema, AppInlineContentSchema, AppStyleSchema>,
      DOMRect
    >();
    const editorDOMRect = editor.domElement?.firstElementChild?.getBoundingClientRect();

    // Traverses all blocks in the editor.
    editor.forEachBlock((block) => {
      // You can set a condition to only show the side menu next to certain blocks here.
      if (false) {
        return true;
      }

      // Gets the block DOMRect.
      const blockElement = editor.domElement?.querySelector(
        `[data-node-type="blockContainer"][data-id="${block.id}"] > [data-content-type]`,
      );
      const domRect = blockElement?.getBoundingClientRect();

      if (domRect && editorDOMRect) {
        newBlockDOMRects.set(
          block,
          new DOMRect(
            // The x-dimensions of the block's DOMRect are taken from the editor's
            // DOMRect, as the side menu would otherwise be offset for nested
            // blocks.
            editorDOMRect.x,
            domRect.y,
            editorDOMRect.width,
            domRect.height,
          ),
        );
      }

      return true;
    });

    setBlockDOMRects(newBlockDOMRects);
  }, [editor]);

  // Set up ResizeObserver to track block height changes
  useEffect(() => {
    if (!editor.domElement) return;

    const resizeObserver = new ResizeObserver(() => {
      // Add a small delay to ensure all height changes have settled
      requestAnimationFrame(() => {
        updateBlockDOMRects();
      });
    });

    // Observe all block containers
    const blockContainers = editor.domElement.querySelectorAll('[data-node-type="blockContainer"]');
    blockContainers.forEach((container) => {
      resizeObserver.observe(container);
    });

    // Also observe the ContradictionWarning container if it exists
    const warningContainer = editor.domElement.closest(
      '.blocknote-custom-styles',
    )?.previousElementSibling;
    if (warningContainer) {
      resizeObserver.observe(warningContainer);
    }

    // Observe the editor container itself for any layout changes
    const editorContainer = editor.domElement.closest('.blocknote-custom-styles');
    if (editorContainer) {
      resizeObserver.observe(editorContainer);
    }

    return () => {
      resizeObserver.disconnect();
    };
  }, [editor.domElement, updateBlockDOMRects]);

  // Update DOMRects when editor content changes
  useEditorChange(() => {
    updateBlockDOMRects();
  });

  // Add a scroll event listener to update positions after scrolling
  useEffect(() => {
    const handleScroll = () => {
      requestAnimationFrame(() => {
        updateBlockDOMRects();
      });
    };

    const editorContainer = editor.domElement?.closest('.blocknote-custom-styles');
    if (editorContainer) {
      editorContainer.addEventListener('scroll', handleScroll);
    }

    return () => {
      if (editorContainer) {
        editorContainer.removeEventListener('scroll', handleScroll);
      }
    };
  }, [editor.domElement, updateBlockDOMRects]);

  return blockDOMRects;
};

const CustomSideMenu = (
  props: SideMenuProps<AppBlockSchema, AppInlineContentSchema, AppStyleSchema>,
) => {
  const isInGiga = useIsUserInGiga();
  const selectedAgent = useAtomValue(selectedAgentAtom);

  // Show side menu only for canonical draft
  if (selectedAgent?.agent_template?.draft_agent_id !== selectedAgent?.id) return;

  // Check if this block has any contradictions
  const blockContradiction = selectedAgent?.policies?.contradictions?.contradictions?.find(
    (contradiction: ContradictionResponse) =>
      contradiction.contradicting_facts.some(
        (fact: ContradictingFactBlockNote) => fact.block_note_id === props.block.id,
      ),
  );

  // Check if this block is the *new* block of a diff (we show buttons only there).
  const diffs = selectedAgent?.policies?.diffs;
  const blockDiff = diffs?.find((diff) => diff.new_block_ids?.includes(props.block.id));

  const shouldShowDiffButtons = !!blockDiff;

  return (
    <SideMenu {...props}>
      {blockContradiction ? (
        <div className="flex mt-1 mr-4">
          <div />
          <ContradictionMarker
            blockId={props.block.id}
            contradiction={blockContradiction.contradiction}
          />
        </div>
      ) : shouldShowDiffButtons && isInGiga ? (
        <div className="flex mt-1 mr-1">
          <AcceptChangeButton {...props} />
          <RejectChangeButton {...props} />
        </div>
      ) : (
        <div />
      )}
    </SideMenu>
  );
};

// Component that controls the side menu positioning. This is a modified
// version of the one found here:
// https://github.com/TypeCellOS/BlockNote/blob/main/packages/react/src/components/SideMenu/SideMenuController.tsx
// We use an instance of this component for each side menu.
const CustomSideMenuController = (props: {
  block: Block<AppBlockSchema, AppInlineContentSchema, AppStyleSchema>;
  domRect: DOMRect;
}) => {
  const editor = useBlockNoteEditor<AppBlockSchema, AppInlineContentSchema, AppStyleSchema>();

  const { block, domRect } = props;

  const callbacks = {
    blockDragStart: editor.sideMenu.blockDragStart,
    blockDragEnd: editor.sideMenu.blockDragEnd,
    freezeMenu: editor.sideMenu.freezeMenu,
    unfreezeMenu: editor.sideMenu.unfreezeMenu,
  };

  const { isMounted, ref, style, getFloatingProps } = useUIElementPositioning(
    true, // Changed to always show side menu
    domRect, // Changed to position provided DOMRect
    1000,
    {
      placement: 'left-start',
    },
  );

  if (!isMounted) {
    return null;
  }

  return (
    <div ref={ref} style={style} {...getFloatingProps()}>
      {/* Changed to always use the `CustomSideMenu` component. */}
      <CustomSideMenu editor={editor} block={block} {...callbacks} />
    </div>
  );
};

// Component that renders a side menu for each block, even if the block isn't
// hovered.
export const PersistentSideMenu = () => {
  const editor = useBlockNoteEditor<AppBlockSchema, AppInlineContentSchema, AppStyleSchema>();

  // Gets the DOMRect of each block in the editor.
  const blockDOMRects = useBlockDOMRects();

  // Slight hack to force the side menus to show up on initial editor render.
  useEffect(() => {
    editor.transact((tr) => {
      tr.setMeta('addToHistory', false);
      editor.replaceBlocks(editor.document, editor.document);
    });
  }, [editor]);

  // Listen for contradiction warning toggle events
  useEffect(() => {
    const handleContradictionToggle = () => {
      // Force a re-render of the side menu by updating block positions
      requestAnimationFrame(() => {
        editor.transact((tr) => {
          tr.setMeta('addToHistory', false);
          editor.replaceBlocks(editor.document, editor.document);
        });
      });
    };

    window.addEventListener('contradictionWarningToggle', handleContradictionToggle);
    return () => {
      window.removeEventListener('contradictionWarningToggle', handleContradictionToggle);
    };
  }, [editor]);

  return (
    <>
      {Array.from(blockDOMRects.entries()).map(([block, domRect]) => {
        return <CustomSideMenuController key={block.id} block={block} domRect={domRect} />;
      })}
    </>
  );
};
