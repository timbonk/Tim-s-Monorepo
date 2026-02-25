import { selectedAgentAtom } from '@/jotai/agents';
import { SideMenuProps, useBlockNoteEditor, useComponentsContext } from '@blocknote/react';
import { useAtom, useAtomValue } from 'jotai';
import { Check } from 'lucide-react';
import { Agent, PolicyDiff } from '@/app/(dashboard)/agents/types';
import { parseMarkdownToBlocks, cleanupStyling } from '../utils/convertMarkdownToBlocknotes';
import { updateAgent } from '@/app/(dashboard)/agents/actions';
import { activeOrgTokenAtom } from '@/jotai/auth';
import useGetFullName from '@/hooks/auth/useGetFullName';
import {
  type AppBlockSchema,
  type AppInlineContentSchema,
  type AppStyleSchema,
  type AppStyledText,
} from '@/lib/blocknote/schema';

// Custom Side Menu button for accepting changes
export const AcceptChangeButton = (
  props: SideMenuProps<AppBlockSchema, AppInlineContentSchema, AppStyleSchema>,
) => {
  const editor = useBlockNoteEditor<AppBlockSchema, AppInlineContentSchema, AppStyleSchema>();
  const Components = useComponentsContext()!;
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const fullName = useGetFullName();

  const handleAccept = () => {
    if (!editor || !props.block) return;

    try {
      // Find the diff for this block
      const blockDiff = selectedAgent?.policies?.diffs?.find((diff) =>
        diff.new_block_ids?.includes(props.block.id),
      );

      if (!blockDiff) {
        return;
      }

      // Remove all old (red) blocks that are being replaced
      if (blockDiff.old_block_ids && blockDiff.old_block_ids.length > 0) {
        const blocksToRemove = editor.document.filter((block) =>
          blockDiff.old_block_ids.includes(block.id),
        );

        if (blocksToRemove.length > 0) {
          editor.removeBlocks(blocksToRemove);
        }
      }

      // Handle the green block - parse markdown if it contains markdown content
      const greenBlock = editor.document.find((block) => block.id === props.block.id);

      if (greenBlock && greenBlock.type !== 'table' && Array.isArray(greenBlock.content)) {
        const content = greenBlock.content;
        if (content.length > 0) {
          // Extract all text from content items and combine them
          const textItems = content.filter((item): item is AppStyledText => item?.type === 'text');
          if (textItems.length > 0) {
            const fullText = textItems.map((item) => item.text).join('');
            const originalStyles = textItems[0]?.styles || {};

            // Check if this looks like markdown
            const mdLike = /(^\s*#)|(^\s*\*\s)|(^\s*\d+\.\s)|\n#{1,6}\s|\n\*|\n\d+\./m.test(
              fullText,
            );

            if (mdLike) {
              // Parse markdown into multiple blocks
              const parseMarkdown = async () => {
                try {
                  const styledBlocks = await parseMarkdownToBlocks({
                    editor,
                    fullText,
                    selectedAgent: (selectedAgent as Agent) || null,
                    originalStyles,
                    greenBlockId: greenBlock.id,
                  });

                  if (styledBlocks.length > 0) {
                    // Find the position where we should insert the new blocks
                    const currentIndex = editor.document.findIndex(
                      (block) => block.id === greenBlock.id,
                    );

                    // Replace the single markdown block with the parsed blocks
                    editor.removeBlocks([greenBlock]);

                    // Insert blocks at the correct position
                    if (currentIndex >= 0 && currentIndex < editor.document.length) {
                      // Insert after the block at currentIndex
                      const referenceBlock = editor.document[currentIndex];
                      editor.insertBlocks(styledBlocks, referenceBlock, 'after');
                    } else if (currentIndex >= editor.document.length) {
                      // Insert at the end
                      editor.insertBlocks(styledBlocks, 'end');
                    } else {
                      // Insert at the beginning
                      editor.insertBlocks(styledBlocks, 'start');
                    }
                  }
                } catch (error) {
                  console.error('Error parsing markdown:', error);
                  // Fallback: just clean up the styling
                  const newContent = cleanupStyling(content);

                  if (greenBlock) {
                    editor.updateBlock(greenBlock, {
                      content: newContent,
                    });
                  }
                }
              };

              parseMarkdown();
            } else {
              // Not markdown - just clean up the styling
              const newContent = cleanupStyling(content);

              editor.updateBlock(greenBlock, {
                content: newContent,
              });
            }
          }
        }
      }

      // 4. Remove the diff entry from agent state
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
      console.error('Error accepting change:', error);
    }
  };

  return (
    <Components.SideMenu.Button
      label="Accept change"
      icon={<Check size={8} color="green" />}
      className="hover:bg-background-secondary hover:cursor-pointer"
      onClick={handleAccept}
    />
  );
};
