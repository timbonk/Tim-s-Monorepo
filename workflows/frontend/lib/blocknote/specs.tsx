/**
 * BlockNote Custom Spec Definitions
 *
 * This file defines the custom block and inline content specs for BlockNote.
 * It contains ONLY pure BlockNote spec definitions with no Agent dependencies
 * to avoid circular imports with types.ts.
 *
 * Agent-related helpers are in ./agentHelpers.ts
 */

import React, { useRef, useEffect, useContext } from 'react';
import { createReactInlineContentSpec, createReactBlockSpec } from '@blocknote/react';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
import { useAtom, useAtomValue } from 'jotai';
import { selectedAgentAtom, activeFileAtom } from '@/jotai/agents';
import { AppRouterContext } from 'next/dist/shared/lib/app-router-context.shared-runtime';
import { APP_ROUTES } from '@/app/routes';
import { debounce } from 'lodash';
import { Plus } from 'lucide-react';

// Import agent helpers from separate file to avoid circular dependency
import {
  getVariableDescription,
  getActionDescription,
  isCodeBlock,
  isActionEnabled,
  AgentDetailFolders,
  AgentDetailFiles,
} from './agentHelpers';

// =============================================================================
// Mention Inline Content
// =============================================================================

/** React component for rendering mentions */
const MentionComponent: React.FC<{ variableName: string }> = ({ variableName }) => {
  const selectedAgent = useAtomValue(selectedAgentAtom);
  const description = getVariableDescription(variableName, selectedAgent);

  return (
    <TooltipProvider delayDuration={300}>
      <Tooltip>
        <TooltipTrigger asChild>
          <span
            style={{
              color: 'var(--color-mention-text)',
              backgroundColor: 'var(--color-mention-bg)',
              borderRadius: '4px',
              padding: '4px 4px 6px 4px',
              margin: '0px 0px',
              display: 'inline-flex',
              alignItems: 'center',
              cursor: 'pointer',
              whiteSpace: 'nowrap',
              userSelect: 'all',
              verticalAlign: 'middle',
              lineHeight: 'normal',
              fontSize: '0.9em',
            }}
          >
            @{variableName}
          </span>
        </TooltipTrigger>
        <TooltipContent side="top" className="max-w-[300px] z-[100]">
          <div className="text-sm">{description}</div>
        </TooltipContent>
      </Tooltip>
    </TooltipProvider>
  );
};

/** Mention inline content spec */
export const Mention = createReactInlineContentSpec(
  {
    type: 'mention',
    propSchema: {
      mention: {
        default: 'Unknown',
      },
    },
    content: 'none',
  },
  {
    render: (props) => {
      const variableName = props.inlineContent.props.mention;
      return <MentionComponent variableName={variableName} />;
    },
  },
);

// =============================================================================
// Action Inline Content
// =============================================================================

/** React component for rendering actions */
const ActionComponent: React.FC<{ actionName: string }> = ({ actionName }) => {
  const selectedAgent = useAtomValue(selectedAgentAtom);
  const [, setActiveFile] = useAtom(activeFileAtom);
  // Use context directly instead of useRouter to handle missing context gracefully
  // (returns null instead of throwing when not in Next.js app context, e.g., headless mode)
  const router = useContext(AppRouterContext);
  const description = getActionDescription(actionName, selectedAgent);
  const isCodeBlockAction = isCodeBlock(actionName, selectedAgent);
  const isEnabled = isActionEnabled(actionName, selectedAgent);

  const debouncedNavigate = useRef(
    debounce((actionName: string, agentId: string) => {
      setActiveFile({
        folder: AgentDetailFolders.ADVANCED,
        file: AgentDetailFiles.CODE_BLOCKS,
        section: actionName,
      });

      // Only navigate if router is available (not in headless mode)
      if (router) {
        router.push(APP_ROUTES.AGENTS.DETAIL.TAB('advanced_code_blocks', agentId), {
          scroll: false,
        });
      }

      if (typeof window !== 'undefined') {
        window.dispatchEvent(
          new CustomEvent('fileSelected', {
            detail: {
              folder: AgentDetailFolders.ADVANCED,
              fileName: AgentDetailFiles.CODE_BLOCKS,
              fileType: 'component',
              section: actionName,
            },
          }),
        );
      }
    }, 300),
  ).current;

  useEffect(() => {
    return () => {
      debouncedNavigate.cancel();
    };
  }, [debouncedNavigate]);

  const handleClick = (e: React.MouseEvent) => {
    if (!isEnabled) {
      e.preventDefault();
      e.stopPropagation();
      return;
    }

    if (isCodeBlockAction && selectedAgent?.id) {
      e.preventDefault();
      e.stopPropagation();

      requestAnimationFrame(() => {
        debouncedNavigate(actionName, selectedAgent.id);
      });
    }
  };

  return (
    <TooltipProvider delayDuration={300}>
      <Tooltip>
        <TooltipTrigger asChild>
          <span
            className="action-inline"
            data-test="action-inline"
            onClick={handleClick}
            style={{
              backgroundColor: isEnabled
                ? 'var(--color-action-bg)'
                : 'var(--color-action-disabled-bg)',
              borderRadius: '4px',
              padding: '4px 4px 6px 4px',
              margin: '0px 0px',
              color: isEnabled ? 'var(--color-action-text)' : 'var(--color-action-disabled-text)',
              display: 'inline-flex',
              alignItems: 'center',
              cursor: isEnabled && isCodeBlockAction ? 'pointer' : 'default',
              whiteSpace: 'nowrap',
              userSelect: 'all',
              verticalAlign: 'middle',
              lineHeight: 'normal',
              fontSize: '0.9em',
              opacity: isEnabled ? 1 : 0.6,
            }}
          >
            {actionName}()
          </span>
        </TooltipTrigger>
        <TooltipContent side="top" className="max-w-[300px] z-[100]">
          <div className="text-sm">
            {description}
            {!isEnabled && <div className="text-xs text-tooltip-text/70 mt-1">(Disabled)</div>}
          </div>
        </TooltipContent>
      </Tooltip>
    </TooltipProvider>
  );
};

/** Action inline content spec */
export const Action = createReactInlineContentSpec(
  {
    type: 'action',
    propSchema: {
      actionName: {
        default: 'Unknown',
      },
    },
    content: 'none',
  },
  {
    render: (props) => {
      const actionName = props.inlineContent.props.actionName;
      return <ActionComponent actionName={actionName} />;
    },
  },
);

/** Helper function to create the "Create code block" menu item */
export const getCreateCodeBlockMenuItem = (onCreateCodeBlock: () => void) => ({
  key: 'paragraph' as const,
  title: 'Create shared code',
  group: 'APIs',
  description: 'Create a new shared code',
  icon: (
    <div
      style={{
        width: '18px',
        height: '18px',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        backgroundColor: 'transparent',
        color: 'var(--color-action-text)',
        fontSize: '14px',
      }}
    >
      <Plus className="h-4 w-4" />
    </div>
  ),
  onItemClick: onCreateCodeBlock,
});

// =============================================================================
// Comment Block
// =============================================================================

/** Comment block spec */
export const CommentBlock = createReactBlockSpec(
  {
    type: 'comment',
    content: 'inline',
    propSchema: {},
  },
  {
    render: (props) => {
      return (
        <div
          className="comment-block"
          data-test="comment-block"
          style={{
            position: 'relative',
            paddingLeft: '15px',
            color: 'var(--color-secondary)',
            fontStyle: 'italic',
            minHeight: '24px',
            width: 'calc(100% - 25px)',
          }}
        >
          <div
            style={{
              position: 'absolute',
              left: '0',
              top: '-7px',
              bottom: '-7px',
              width: '3px',
              backgroundColor: 'var(--color-secondary)',
              zIndex: '1',
            }}
          />
          <div
            ref={props.contentRef}
            style={{
              position: 'relative',
              zIndex: '2',
              padding: '2px 0',
              width: '100%',
            }}
          />
        </div>
      );
    },
  },
);
