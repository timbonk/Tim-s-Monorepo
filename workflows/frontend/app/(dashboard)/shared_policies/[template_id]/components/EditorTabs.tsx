'use client';

import { useState, useEffect, useMemo, useRef } from 'react';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs';
import { MarkdownEditor } from '@/components/Markdown/DynamicEditor';
import { NonTechnicalDifferenceView } from '@/components/non-technical-difference-view';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import type { SharedPolicyVersion, SharedPolicyTemplate, BlockNotePayload } from '../../types';
import { cn } from '@/lib/utils';
import { parseBoldMarkdown } from '../../utils';

const TAB_TRIGGER_CLASSES =
  'relative pb-3 data-[state=active]:after:absolute data-[state=active]:after:bottom-0 data-[state=active]:after:left-0 data-[state=active]:after:right-0 data-[state=active]:after:h-[2px] data-[state=active]:after:bg-primary after:absolute after:bottom-0 after:left-0 after:right-0 after:h-[2px] after:bg-primary after:scale-x-0 after:origin-left data-[state=active]:after:scale-x-100 after:transition-transform after:duration-300 after:ease-out';

interface VersionCharCounts {
  previousText: string;
  currentText: string;
  charDiff: number;
}

interface EditorTabsProps {
  isDraftView: boolean;
  selectedVersion: SharedPolicyVersion | null;
  previousVersion: SharedPolicyVersion | null;
  versionCharCounts: VersionCharCounts | null;
  editorBlocks: BlockNotePayload['blocks'];
  editorKey: string;
  onEditorChange: (blocks: BlockNotePayload['blocks']) => void;
  isGigaEmployee: boolean;
  template: SharedPolicyTemplate | null;
  latestVersion: SharedPolicyVersion | null;
  onUpdateInternalMetadata?: (
    versionId: string,
    summary?: string,
    scenarioPrompt?: string,
    runtimeConditionExpr?: string,
  ) => Promise<void>;
}

export const EditorTabs = ({
  isDraftView,
  selectedVersion,
  previousVersion,
  versionCharCounts,
  editorBlocks,
  editorKey,
  onEditorChange,
  isGigaEmployee,
  template,
  latestVersion,
  onUpdateInternalMetadata,
}: EditorTabsProps) => {
  const [selectedTab, setSelectedTab] = useState<string>('editor');
  const [isEditing, setIsEditing] = useState(false);
  const [editedSummary, setEditedSummary] = useState<string>('');
  const [editedPrompt, setEditedPrompt] = useState<string>('');
  const [editedRuntimeCondition, setEditedRuntimeCondition] = useState<string>('');
  const [isSaving, setIsSaving] = useState(false);
  const [showConfirmDialog, setShowConfirmDialog] = useState(false);
  const [hasUnsavedChanges, setHasUnsavedChanges] = useState(false);
  const [editingVersionId, setEditingVersionId] = useState<string | null>(null);
  const [showUnsavedChangesDialog, setShowUnsavedChangesDialog] = useState(false);
  const lastSyncedVersionId = useRef<string | null>(null);

  // Version to display - use selectedVersion, but editingVersionId tracks what we're editing
  const displayVersion = selectedVersion;

  // Calculate agents using the version being edited
  const agentsUsingThisVersion = useMemo(() => {
    if (!template || !editingVersionId) return [];

    return (template.attached_agents || []).filter(
      (agent) =>
        agent.pinned_version_id === editingVersionId ||
        (!agent.pinned_version_id && latestVersion?.id === editingVersionId),
    );
  }, [template, editingVersionId, latestVersion]);

  // Sync form when version changes
  useEffect(() => {
    if (!selectedVersion?.computed?.scenario_section) return;

    const versionChanged = lastSyncedVersionId.current !== selectedVersion.id;
    if (!versionChanged) return;

    // Switching versions with unsaved changes → warn user
    if (hasUnsavedChanges && editingVersionId && editingVersionId !== selectedVersion.id) {
      setShowUnsavedChangesDialog(true);
      return;
    }

    // Safe to sync form to new version
    setEditedSummary(selectedVersion.computed.scenario_section.summary || '');
    setEditedPrompt(selectedVersion.computed.scenario_section.scenario_prompt || '');
    setEditedRuntimeCondition(
      selectedVersion.computed.scenario_section.runtime_condition_expr || '',
    );
    setEditingVersionId(selectedVersion.id);
    setHasUnsavedChanges(false);
    setIsEditing(false);
    lastSyncedVersionId.current = selectedVersion.id;
  }, [selectedVersion, hasUnsavedChanges, editingVersionId]);

  const handleSaveClick = () => {
    setShowConfirmDialog(true);
  };

  const handleConfirmSave = async () => {
    if (!onUpdateInternalMetadata || !editingVersionId) return;

    setShowConfirmDialog(false);
    setIsSaving(true);
    try {
      await onUpdateInternalMetadata(
        editingVersionId,
        editedSummary,
        editedPrompt,
        editedRuntimeCondition,
      );
      setHasUnsavedChanges(false);
      setIsEditing(false);
    } catch {
      // Error handling is done in the mutation hook
    } finally {
      setIsSaving(false);
    }
  };

  const handleCancel = () => {
    const scenarioSection = selectedVersion?.computed?.scenario_section;
    if (scenarioSection) {
      setEditedSummary(scenarioSection.summary || '');
      setEditedPrompt(scenarioSection.scenario_prompt || '');
      setEditedRuntimeCondition(scenarioSection.runtime_condition_expr || '');
    }
    setHasUnsavedChanges(false);
    setIsEditing(false);
  };

  const handleDiscardAndSwitch = () => {
    // Allow the useEffect to sync to selectedVersion
    setHasUnsavedChanges(false);
    lastSyncedVersionId.current = null; // Force re-sync
    setShowUnsavedChangesDialog(false);
  };

  const handleStayOnVersion = () => {
    // Update lastSyncedVersionId to prevent the dialog from reappearing
    // when selectedVersion prop reference changes (e.g., from React Query refetch)
    lastSyncedVersionId.current = editingVersionId;
    setShowUnsavedChangesDialog(false);
  };

  return (
    <div className="flex-1 overflow-hidden bg-background p-6 flex flex-col min-h-0">
      <Tabs
        value={isDraftView ? 'editor' : selectedTab}
        onValueChange={setSelectedTab}
        className="flex-1 flex flex-col min-h-0"
      >
        {/* Tab Headers */}
        {!isDraftView && selectedVersion && (
          <TabsList className="mb-4 w-fit">
            <TabsTrigger value="editor" className={TAB_TRIGGER_CLASSES}>
              Editor
            </TabsTrigger>
            <TabsTrigger value="changes" className={TAB_TRIGGER_CLASSES}>
              Changes
            </TabsTrigger>
            {displayVersion?.computed?.scenario_section?.scenario_prompt && isGigaEmployee && (
              <TabsTrigger value="internal" className={TAB_TRIGGER_CLASSES}>
                Internal
              </TabsTrigger>
            )}
          </TabsList>
        )}

        {/* Editor Tab Content */}
        <TabsContent value="editor" className="flex-1 mt-0 overflow-hidden">
          {isDraftView ? (
            <div className="h-full rounded-lg border overflow-auto">
              <MarkdownEditor
                key={editorKey}
                value={editorBlocks}
                onChange={onEditorChange}
                minHeight="calc(100vh - 200px)"
                allowCreateCodeBlock={false}
                allowTestCaseGeneration={false}
              />
            </div>
          ) : selectedVersion ? (
            <div className="h-full rounded-lg border overflow-auto">
              <MarkdownEditor
                key={`version-${selectedVersion.id}`}
                value={selectedVersion.blocks_snapshot?.blocks || []}
                onChange={() => {}}
                disabled
                minHeight="calc(100vh - 200px)"
                allowCreateCodeBlock={false}
                allowTestCaseGeneration={false}
              />
            </div>
          ) : (
            <div className="flex items-center justify-center h-full text-muted-foreground bg-muted/10 rounded-lg border">
              Select a version to view
            </div>
          )}
        </TabsContent>

        {/* Changes Tab Content - Shows diff with previous version */}
        {!isDraftView && selectedVersion && (
          <TabsContent value="changes" className="flex-1 mt-0 overflow-hidden">
            <div className="h-full bg-muted/10 rounded-lg border overflow-auto p-6">
              {previousVersion && versionCharCounts ? (
                <div className="space-y-4">
                  <div className="flex items-center gap-3 mb-4">
                    <div className="flex items-center gap-2 text-sm">
                      <span className="text-muted-foreground">v{previousVersion.version}</span>
                      <span className="text-muted-foreground">→</span>
                      <span className="text-foreground font-semibold">
                        v{selectedVersion.version}
                      </span>
                    </div>
                    <div className="h-4 w-px bg-border" />
                    <div className="flex items-center gap-1 text-xs">
                      {versionCharCounts.charDiff !== 0 && (
                        <span
                          className={cn(
                            'font-semibold',
                            versionCharCounts.charDiff > 0 ? 'text-green-400' : 'text-red-400',
                          )}
                        >
                          {versionCharCounts.charDiff > 0 ? '+' : ''}
                          {versionCharCounts.charDiff}
                        </span>
                      )}
                      <span className="text-muted-foreground">
                        {versionCharCounts.charDiff === 0 ? 'No changes' : 'chars'}
                      </span>
                    </div>
                  </div>
                  <NonTechnicalDifferenceView
                    original={versionCharCounts.previousText}
                    modified={versionCharCounts.currentText}
                    leftTitle={`Version ${previousVersion.version}`}
                    rightTitle={`Version ${selectedVersion.version}`}
                  />
                </div>
              ) : (
                <div className="flex items-center justify-center h-full">
                  <div className="text-center space-y-2">
                    <p className="text-muted-foreground">No previous version to compare</p>
                    <p className="text-sm text-muted-foreground">
                      This is the first published version
                    </p>
                  </div>
                </div>
              )}
            </div>
          </TabsContent>
        )}

        {/* Internal Tab Content - Giga only */}
        {!isDraftView &&
          displayVersion?.computed?.scenario_section?.scenario_prompt &&
          isGigaEmployee && (
            <TabsContent value="internal" className="flex-1 mt-0 overflow-hidden">
              <div className="h-full bg-muted/10 rounded-lg border overflow-auto flex flex-col">
                {/* Sticky Header */}
                <div className="sticky top-0 z-10 bg-background/95 backdrop-blur-sm border-b px-6 py-4">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-3">
                      <div className="h-2 w-2 rounded-full bg-blue-500 animate-pulse" />
                      <h3 className="text-base font-semibold text-foreground">
                        Computed Scenario Data
                      </h3>
                    </div>
                    <div className="flex items-center gap-3">
                      {displayVersion?.computed?.scenario_section?.name && (
                        <span className="px-2.5 py-1 text-xs font-medium rounded bg-muted text-muted-foreground border">
                          {displayVersion.computed.scenario_section.name}
                        </span>
                      )}
                      <span className="px-2.5 py-1 text-xs font-semibold rounded bg-blue-500/20 text-blue-300 border border-blue-500/30">
                        Internal Only
                      </span>
                      {onUpdateInternalMetadata && (
                        <div className="flex gap-2">
                          {isEditing ? (
                            <>
                              <Button
                                size="sm"
                                variant="outline"
                                onClick={handleCancel}
                                disabled={isSaving}
                                className="h-8"
                              >
                                Cancel
                              </Button>
                              <Button
                                size="sm"
                                onClick={handleSaveClick}
                                disabled={isSaving}
                                className="h-8"
                              >
                                {isSaving ? 'Saving...' : 'Save'}
                              </Button>
                            </>
                          ) : (
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() => setIsEditing(true)}
                              className="h-8"
                            >
                              Edit
                            </Button>
                          )}
                        </div>
                      )}
                    </div>
                  </div>
                </div>

                {/* Content Sections */}
                <div className="p-6 space-y-6 flex-1 overflow-auto">
                  {/* 1. Summary Section */}
                  <div>
                    <div className="flex items-center justify-between mb-3">
                      <h4 className="text-sm font-semibold text-foreground">Summary</h4>
                      <span className="px-1.5 py-0.5 text-[10px] font-medium rounded bg-purple-500/10 text-purple-400 border border-purple-500/20">
                        AI-Generated
                      </span>
                    </div>
                    {isEditing ? (
                      <Textarea
                        value={editedSummary}
                        onChange={(e) => {
                          setEditedSummary(e.target.value);
                          setHasUnsavedChanges(true);
                        }}
                        rows={4}
                        className="bg-background font-sans"
                        placeholder="Enter summary..."
                      />
                    ) : displayVersion?.computed?.scenario_section?.summary ? (
                      <div className="bg-muted/50 rounded-lg border p-4">
                        <p className="text-sm text-foreground leading-relaxed border-l-2 border-purple-500/30 pl-3">
                          {parseBoldMarkdown(displayVersion.computed.scenario_section.summary)}
                        </p>
                      </div>
                    ) : (
                      <div className="bg-muted/30 rounded-lg border border-dashed p-4">
                        <p className="text-sm text-muted-foreground italic">No summary generated</p>
                      </div>
                    )}
                  </div>

                  {/* 2. Allowed Tools Section */}
                  <div>
                    <div className="flex items-center justify-between mb-3">
                      <h4 className="text-sm font-semibold text-foreground">Allowed Tools</h4>
                      <span className="px-1.5 py-0.5 text-[10px] font-medium rounded bg-green-500/10 text-green-400 border border-green-500/20">
                        {displayVersion?.computed?.scenario_section?.allowed_tools?.length || 0}{' '}
                        tools
                      </span>
                    </div>
                    {displayVersion?.computed?.scenario_section?.allowed_tools &&
                    displayVersion.computed.scenario_section.allowed_tools.length > 0 ? (
                      <div className="bg-muted/50 rounded-lg border p-4">
                        <div className="flex flex-wrap gap-2">
                          {displayVersion.computed.scenario_section.allowed_tools.map(
                            (tool: string, idx: number) => (
                              <span
                                key={idx}
                                className="inline-flex items-center px-2.5 py-1.5 text-xs font-medium rounded-md bg-green-500/10 text-green-300 border border-green-500/20 hover:bg-green-500/20 transition-colors"
                              >
                                {tool}
                              </span>
                            ),
                          )}
                        </div>
                      </div>
                    ) : (
                      <div className="bg-muted/30 rounded-lg border border-dashed p-4">
                        <p className="text-sm text-muted-foreground italic">
                          No tools referenced in scenario
                        </p>
                      </div>
                    )}
                  </div>

                  {/* 3. Runtime Condition Section */}
                  <div>
                    <div className="flex items-center justify-between mb-3">
                      <h4 className="text-sm font-semibold text-foreground">Runtime Condition</h4>
                      <span className="px-1.5 py-0.5 text-[10px] font-medium rounded bg-amber-500/10 text-amber-400 border border-amber-500/20">
                        {editedRuntimeCondition ||
                        displayVersion?.computed?.scenario_section?.runtime_condition_expr
                          ? 'Conditional'
                          : 'Always eligible'}
                      </span>
                    </div>
                    {isEditing ? (
                      <Input
                        value={editedRuntimeCondition}
                        onChange={(e) => {
                          setEditedRuntimeCondition(e.target.value);
                          setHasUnsavedChanges(true);
                        }}
                        className="bg-background font-mono text-[13px]"
                        placeholder="e.g. plan == 'enterprise'"
                      />
                    ) : displayVersion?.computed?.scenario_section?.runtime_condition_expr ? (
                      <div className="bg-muted/50 rounded-lg border p-4">
                        <code className="text-sm font-mono text-foreground">
                          {displayVersion.computed.scenario_section.runtime_condition_expr}
                        </code>
                      </div>
                    ) : (
                      <div className="bg-muted/30 rounded-lg border border-dashed p-4">
                        <p className="text-sm text-muted-foreground italic">
                          No condition set — always eligible for injection
                        </p>
                      </div>
                    )}
                  </div>

                  {/* 4. Generated Prompt Section */}
                  <div>
                    <div className="flex items-center justify-between mb-3">
                      <h4 className="text-sm font-semibold text-foreground">System Prompt</h4>
                      <span className="px-1.5 py-0.5 text-[10px] font-medium rounded bg-blue-500/10 text-blue-400 border border-blue-500/20">
                        {isEditing
                          ? editedPrompt.length
                          : displayVersion?.computed?.scenario_section?.scenario_prompt?.length ||
                            0}{' '}
                        chars
                      </span>
                    </div>
                    {isEditing ? (
                      <Textarea
                        value={editedPrompt}
                        onChange={(e) => {
                          setEditedPrompt(e.target.value);
                          setHasUnsavedChanges(true);
                        }}
                        rows={16}
                        className="bg-background font-mono text-[13px] leading-relaxed"
                        placeholder="Enter system prompt..."
                      />
                    ) : (
                      <div className="bg-muted/50 rounded-lg border p-6">
                        <pre className="whitespace-pre-wrap text-[13px] leading-relaxed text-foreground font-mono selection:bg-blue-500/30">
                          {displayVersion?.computed?.scenario_section?.scenario_prompt || ''}
                        </pre>
                      </div>
                    )}
                  </div>
                </div>
              </div>
            </TabsContent>
          )}
      </Tabs>

      {/* Confirmation Dialog */}
      <Dialog open={showConfirmDialog} onOpenChange={setShowConfirmDialog}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle>Update Version Metadata</DialogTitle>
            <DialogDescription>
              Are you sure you want to update the summary and system prompt for this version?
            </DialogDescription>
          </DialogHeader>
          <div className="py-4 space-y-4">
            {agentsUsingThisVersion.length > 0 ? (
              <div>
                <p className="text-sm font-medium mb-2">
                  This will affect {agentsUsingThisVersion.length} agent
                  {agentsUsingThisVersion.length !== 1 ? 's' : ''} using this version:
                </p>
                <div className="max-h-32 overflow-y-auto border rounded-md p-3 bg-muted/30">
                  <div className="space-y-1">
                    {agentsUsingThisVersion.map((agent) => (
                      <div key={agent.agent_id} className="text-sm">
                        <span className="font-medium">{agent.agent_name}</span>
                        {agent.pinned_version_number && (
                          <span className="text-muted-foreground ml-2">
                            (v
                            {agent.pinned_version_number})
                          </span>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            ) : (
              <div className="bg-muted/30 rounded-lg border border-dashed p-4">
                <p className="text-sm text-muted-foreground">
                  No agents are currently using this version.
                </p>
              </div>
            )}
            <div className="rounded-md bg-yellow-500/10 border border-yellow-500/20 p-3">
              <p className="text-sm text-yellow-600 dark:text-yellow-400">
                <strong>Note:</strong> Changes to the system prompt will affect how agents using
                this version behave.
              </p>
            </div>
          </div>
          <DialogFooter>
            <Button
              variant="outline"
              onClick={() => setShowConfirmDialog(false)}
              disabled={isSaving}
            >
              Cancel
            </Button>
            <Button onClick={handleConfirmSave} disabled={isSaving}>
              {isSaving ? 'Saving...' : 'Update Metadata'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Unsaved Changes Warning Dialog */}
      <Dialog open={showUnsavedChangesDialog} onOpenChange={setShowUnsavedChangesDialog}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle>Unsaved Changes</DialogTitle>
            <DialogDescription>
              You have unsaved changes to the current version. What would you like to do?
            </DialogDescription>
          </DialogHeader>
          <div className="py-4">
            <div className="rounded-md bg-yellow-500/10 border border-yellow-500/20 p-3">
              <p className="text-sm text-yellow-600 dark:text-yellow-400">
                <strong>Warning:</strong> If you discard changes, your edits will be lost and cannot
                be recovered.
              </p>
            </div>
          </div>
          <DialogFooter className="flex-col sm:flex-row gap-2">
            <Button variant="outline" onClick={handleStayOnVersion}>
              Keep Editing
            </Button>
            <Button variant="destructive" onClick={handleDiscardAndSwitch}>
              Discard Changes
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
};
