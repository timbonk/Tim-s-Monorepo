'use client';

import { useState, useEffect, useRef, useCallback, useMemo } from 'react';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Label } from '@/components/ui/label';
import type { SharedPolicyTemplate } from '../types';
import { useUpdateSharedPolicyMetadata } from '../hooks/useSharedPolicyMutations';
import { useTeams } from '@/hooks/useTeams';
import { getTeamDisplayName } from '../utils';

interface MetadataEditorProps {
  template: SharedPolicyTemplate;
  showTeamAndType?: boolean;
  draftRuntimeConditionExpr?: string;
}

export const MetadataEditor = ({
  template,
  showTeamAndType = true,
  draftRuntimeConditionExpr,
}: MetadataEditorProps) => {
  const { updateMetadata, isPending } = useUpdateSharedPolicyMetadata();
  const { availableTeams } = useTeams();
  const effectiveRuntimeConditionExpr =
    draftRuntimeConditionExpr ?? template.draft_runtime_condition_expr ?? '';
  const [name, setName] = useState(template.name);
  const [description, setDescription] = useState(template.description || '');
  const [runtimeConditionExpr, setRuntimeConditionExpr] = useState(effectiveRuntimeConditionExpr);
  const descriptionRef = useRef<HTMLTextAreaElement>(null);

  // Helper function to auto-resize textarea
  const resizeTextarea = useCallback((element: HTMLTextAreaElement) => {
    element.style.height = 'auto';
    element.style.height = element.scrollHeight + 'px';
  }, []);

  // Update local state when template changes
  useEffect(() => {
    setName(template.name);
    setDescription(template.description || '');

    // Auto-resize description on load
    if (descriptionRef.current) {
      resizeTextarea(descriptionRef.current);
    }
  }, [template.id, template.name, template.description, resizeTextarea]);

  useEffect(() => {
    setRuntimeConditionExpr(effectiveRuntimeConditionExpr);
  }, [effectiveRuntimeConditionExpr]);

  const handleNameBlur = useCallback(async () => {
    if (name.trim() && name !== template.name) {
      try {
        await updateMetadata(template.id, 'name', name.trim());
      } catch (error) {
        console.error(
          'Failed to update name:',
          error instanceof Error ? error.message : String(error),
        );
        setName(template.name); // Reset on error
      }
    } else {
      setName(template.name); // Reset if empty or unchanged
    }
  }, [name, template, updateMetadata]);

  const handleDescriptionBlur = useCallback(async () => {
    const trimmedDescription = description.trim();
    const templateDescription = template.description?.trim() || '';

    if (trimmedDescription !== templateDescription) {
      try {
        await updateMetadata(template.id, 'description', trimmedDescription);
      } catch (error) {
        console.error(
          'Failed to update description:',
          error instanceof Error ? error.message : String(error),
        );
        setDescription(template.description || ''); // Reset on error
      }
    }
  }, [description, template, updateMetadata]);

  const handleRuntimeConditionBlur = useCallback(async () => {
    const trimmed = runtimeConditionExpr.trim();
    const original = effectiveRuntimeConditionExpr.trim();

    if (trimmed !== original) {
      try {
        await updateMetadata(template.id, 'runtime_condition_expr', trimmed);
      } catch (error) {
        console.error(
          'Failed to update runtime condition:',
          error instanceof Error ? error.message : String(error),
        );
        setRuntimeConditionExpr(effectiveRuntimeConditionExpr);
      }
    }
  }, [runtimeConditionExpr, effectiveRuntimeConditionExpr, template, updateMetadata]);

  const teamDisplay = useMemo(() => {
    return getTeamDisplayName(template.team_id, availableTeams);
  }, [template.team_id, availableTeams]);

  return (
    <div className="space-y-4">
      <h3 className="text-xs font-semibold text-secondary uppercase tracking-wider">Details</h3>

      {/* Name */}
      <div>
        <Label className="text-xs text-secondary uppercase tracking-wider mb-2 block">Name</Label>
        <Input
          value={name}
          onChange={(e) => setName(e.target.value)}
          onBlur={handleNameBlur}
          onKeyDown={(e) => {
            if (e.key === 'Enter') {
              e.currentTarget.blur();
            }
          }}
          disabled={isPending}
          className="h-auto p-0 border-0 bg-transparent text-sm text-primary font-medium focus-visible:ring-0 focus-visible:ring-offset-0 shadow-none"
        />
      </div>

      {/* Description */}
      <div>
        <Label className="text-xs text-secondary uppercase tracking-wider mb-2 block">
          Description
        </Label>
        <Textarea
          ref={descriptionRef}
          value={description}
          onChange={(e) => {
            setDescription(e.target.value);
            resizeTextarea(e.target);
          }}
          onBlur={handleDescriptionBlur}
          onFocus={(e) => {
            resizeTextarea(e.target);
          }}
          placeholder="Click to add description..."
          disabled={isPending}
          rows={1}
          className="resize-none p-0 !border-0 bg-transparent text-sm text-secondary leading-relaxed !ring-0 focus-visible:!ring-0 focus-visible:!border-0 focus:!ring-0 focus:!border-0 !outline-none shadow-none placeholder:text-placeholder placeholder:italic overflow-hidden"
          style={{ minHeight: '20px' }}
        />
      </div>

      {/* Runtime Condition */}
      <div>
        <Label className="text-xs text-secondary uppercase tracking-wider mb-2 block">
          Runtime Condition
        </Label>
        <Input
          value={runtimeConditionExpr}
          onChange={(e) => setRuntimeConditionExpr(e.target.value)}
          onBlur={handleRuntimeConditionBlur}
          onKeyDown={(e) => {
            if (e.key === 'Enter') {
              e.currentTarget.blur();
            }
          }}
          placeholder="e.g. plan == 'enterprise'"
          disabled={isPending}
          className="h-auto p-0 border-0 bg-transparent text-sm text-secondary font-mono focus-visible:ring-0 focus-visible:ring-offset-0 shadow-none placeholder:text-placeholder placeholder:italic"
        />
        {!runtimeConditionExpr && (
          <p className="text-[11px] text-muted-foreground mt-1">
            Empty = always eligible for injection
          </p>
        )}
      </div>

      {/* Team & Type */}
      {showTeamAndType && (
        <div className="space-y-3 pt-2">
          <div className="flex items-center gap-2">
            <Label className="text-xs font-semibold text-secondary uppercase tracking-wider">
              Team:
            </Label>
            <span className="px-2.5 py-1 text-xs font-semibold rounded-md inline-flex items-center gap-1.5 bg-emerald-500/10 dark:bg-emerald-500/20 text-emerald-600 dark:text-emerald-400 border border-emerald-500/30 dark:border-emerald-500/40">
              <span className="inline-block w-1.5 h-1.5 rounded-full bg-emerald-500 dark:bg-emerald-400" />
              {teamDisplay}
            </span>
          </div>
          <div className="flex items-center gap-2">
            <Label className="text-xs font-semibold text-secondary uppercase tracking-wider">
              Type:
            </Label>
            <span className="px-2.5 py-1 text-xs font-semibold rounded-md bg-blue-500/10 dark:bg-blue-500/20 text-blue-600 dark:text-blue-400 border border-blue-500/30 dark:border-blue-500/40">
              {template.policy_type}
            </span>
          </div>
        </div>
      )}
    </div>
  );
};
