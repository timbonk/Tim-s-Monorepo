import { selectedAgentAtom } from '@/jotai/agents';
import { SideMenuProps, useBlockNoteEditor, useComponentsContext } from '@blocknote/react';
import { useAtom, useAtomValue } from 'jotai';
import { X } from 'lucide-react';
import { Agent, PolicyDiff } from '@/app/(dashboard)/agents/types';
import { updateAgent } from '@/app/(dashboard)/agents/actions';
import { activeOrgTokenAtom } from '@/jotai/auth';
import useGetFullName from '@/hooks/auth/useGetFullName';
import {
  type AppBlockSchema,
  type AppInlineContentSchema,
  type AppStyleSchema,
} from '@/lib/blocknote/schema';
import { cleanupStyling } from '../utils/convertMarkdownToBlocknotes';

// Custom Side Menu button for rejecting changes
export const RejectChangeButton = (
  props: SideMenuProps<AppBlockSchema, AppInlineContentSchema, AppStyleSchema>,
) => {
  const editor = useBlockNoteEditor<AppBlockSchema, AppInlineContentSchema, AppStyleSchema>();
  const Components = useComponentsContext()!;
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const fullName = useGetFullName();

  const handleReject = () => {
    if (!editor || !props.block) return;

    try {
      // Find the diff for this block
      const blockDiff = selectedAgent?.policies?.diffs?.find((diff) =>
        diff.new_block_ids?.includes(props.block.id),
      );

      if (!blockDiff) {
        return;
      }

      // 1. Remove the green (added) block
      const greenBlock = editor.document.find((block) => block.id === props.block.id);
      if (greenBlock) {
        editor.removeBlocks([greenBlock]);
      }

      // 2. Clean up all red blocks (strip diff styling)
      if (blockDiff.old_block_ids && blockDiff.old_block_ids.length > 0) {
        const redBlocks = editor.document.filter((block) =>
          blockDiff.old_block_ids.includes(block.id),
        );

        redBlocks.forEach((redBlock) => {
          // Clean up the main block content
          if (redBlock.type !== 'table' && Array.isArray(redBlock.content)) {
            const newContent = cleanupStyling(redBlock.content);
            editor.updateBlock(redBlock, {
              content: newContent,
            });
          }

          // Recursively clean up nested children blocks
          if (Array.isArray(redBlock.children)) {
            redBlock.children.forEach((childBlock) => {
              if (childBlock.type !== 'table' && Array.isArray(childBlock.content)) {
                const newChildContent = cleanupStyling(childBlock.content);
                editor.updateBlock(childBlock, {
                  content: newChildContent,
                });
              }
            });
          }
        });
      }

      // 3. Remove the diff entry from agent state
      if (!selectedAgent?.policies) {
        return;
      }

      const newDiffs = (selectedAgent.policies.diffs || []).filter(
        (diff) => !diff.new_block_ids?.includes(props.block.id),
      ) as PolicyDiff[];

      const updatedAgent: Agent = {
        ...selectedAgent,
        policies: {
          ...selectedAgent.policies,
          diffs: newDiffs,
        },
      };

      setSelectedAgent(updatedAgent);

      // Force the editor to trigger its onChange handler
      setTimeout(() => {
        if (editor.onChange) {
          editor.onChange(() => editor.document);
        }
      }, 10);

      // Save the updated agent state to the backend
      if (accessToken) {
        updateAgent(accessToken, fullName, updatedAgent, true).catch((error) => {
          console.error('Error saving agent state:', error);
        });
      }
    } catch (error) {
      console.error('Error rejecting change:', error);
    }
  };

  return (
    <Components.SideMenu.Button
      label="Reject change"
      icon={<X size={12} color="red" />}
      className="hover:bg-background-secondary hover:cursor-pointer"
      onClick={handleReject}
    />
  );
};
