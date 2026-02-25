'use client';

import CodeEditor from '@/components/inputs/CodeEditor';
import { TextContainer } from '@/components/containers/TextContainer';
import { Body, Heading5 } from '@/components/typography/brand';
import { selectedAgentAtom } from '@/jotai/agents';
import { useAtom } from 'jotai';
import { useCallback, useRef, useState, useEffect, useMemo } from 'react';
import { useIsAgentLocked } from '@/app/(dashboard)/agents/hooks/useIsAgentLocked';

const GlobalVariables = () => {
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const isAgentDisabled = useIsAgentLocked(selectedAgent);

  // Use a ref instead of state for initialLoad to avoid re-renders
  const initialLoadRef = useRef(true);

  // Keep track of content that came from user edits
  const userEditedContentRef = useRef<string | null>(null);

  // Local state prefers staged schema if present
  const [localSchema, setLocalSchema] = useState<any>(
    selectedAgent?.staged_changes?.variable_store_schema ?? selectedAgent?.variable_store_schema,
  );

  // Track if we're currently syncing from agent to local state
  const isSyncingFromAgentRef = useRef(false);

  // Clear initialLoad after a timeout
  useEffect(() => {
    const timer = setTimeout(() => {
      initialLoadRef.current = false;
    }, 300);

    return () => clearTimeout(timer);
  }, []);

  // Sync local schema when selectedAgent changes
  useEffect(() => {
    if (!selectedAgent?.id) return;

    const staged = selectedAgent.staged_changes?.variable_store_schema;
    const live = selectedAgent.variable_store_schema;

    const source = staged ?? live;
    const stringified = JSON.stringify(source);

    if (userEditedContentRef.current !== stringified) {
      isSyncingFromAgentRef.current = true;
      setLocalSchema(source);
      setTimeout(() => {
        isSyncingFromAgentRef.current = false;
      }, 50);
    }
  }, [
    selectedAgent?.id,
    selectedAgent?.variable_store_schema,
    selectedAgent?.staged_changes?.variable_store_schema,
  ]);

  // Handle schema change and update agent state
  const handleSchemaChange = useCallback(
    (value: string) => {
      // Skip if this is the very first load
      if (initialLoadRef.current) return;

      // Skip if we're currently syncing from agent data
      // This prevents loops and overwrites
      if (isSyncingFromAgentRef.current) return;

      try {
        const parsed = JSON.parse(value.trim());
        setLocalSchema(parsed);

        // Store the user-edited content for reference
        userEditedContentRef.current = value.trim();

        if (!selectedAgent) return;

        if (selectedAgent.staged_changes?.variable_store_schema !== undefined) {
          // Update staged value
          setSelectedAgent({
            ...selectedAgent,
            staged_changes: {
              ...selectedAgent.staged_changes,
              variable_store_schema: parsed,
            },
          });
        } else {
          // Update live value directly
          setSelectedAgent({
            ...selectedAgent,
            variable_store_schema: parsed,
          });
        }
      } catch (e) {
        console.error('Invalid JSON in schema:', e);
        // Even if parsing fails, we want to keep track of user's input
        userEditedContentRef.current = value.trim();
      }
    },
    [selectedAgent, setSelectedAgent],
  );

  // Diff resolve handler
  const handleSchemaDiffResolved = useCallback(
    (final: string) => {
      let parsed: any;
      try {
        parsed = JSON.parse(final.trim());
      } catch (e) {
        console.error('Invalid JSON while resolving variable store schema diff:', e);
        return;
      }

      setLocalSchema(parsed);

      setSelectedAgent((prev) =>
        prev
          ? {
              ...prev,
              variable_store_schema: parsed,
              staged_changes: {
                ...prev.staged_changes,
                variable_store_schema: undefined,
              },
            }
          : prev,
      );
    },
    [setSelectedAgent],
  );

  // Stringify with memoization to avoid unnecessary re-renders
  const stringifiedSchema = useMemo(() => {
    try {
      return JSON.stringify(localSchema, null, 2);
    } catch (e) {
      return '{}';
    }
  }, [localSchema]);

  return (
    <div className="flex flex-col h-screen w-full">
      <div className="h-[calc(100vh-140px)]">
        <TextContainer variant="heading-5" isForm={true}>
          <Heading5
            subheader="Define variables available to the agent throughout the conversation."
            isBorder={true}
          >
            Global variables
          </Heading5>
          <div className="flex h-[calc(100vh-250px)]">
            <CodeEditor
              original={
                selectedAgent?.staged_changes?.variable_store_schema !== undefined
                  ? JSON.stringify(selectedAgent.variable_store_schema ?? {}, null, 2)
                  : undefined
              }
              value={JSON.stringify(localSchema ?? {}, null, 2)}
              onChange={handleSchemaChange}
              onDiffResolved={handleSchemaDiffResolved}
              language="json-schema"
              placeholder="Enter your JSON schema here..."
              disabled={isAgentDisabled}
            />
          </div>
          <div className="h-[54px] bg-background border-t border-border px-4 py-3 flex items-center justify-between z-10">
            <div className="flex items-center gap-2"></div>
            <div>
              <Body>Syntax: JSON</Body>
            </div>
            <div className="flex items-center gap-2"></div>
          </div>
        </TextContainer>
      </div>
    </div>
  );
};

export default GlobalVariables;
