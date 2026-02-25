'use client';

import { useState, useMemo, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { ChevronLeft } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { useListTemplates, useGetVersions, useUpdateVersionInternalMetadata } from '../page.state';
import type { SharedPolicyTemplate, SharedPolicyVersion } from '../types';
import { MetadataEditor } from '../components/MetadataEditor';
import { VersionTimeline } from '../components/VersionTimeline';
import { AttachedAgentsList } from '../components/AttachedAgentsList';
import { AttachAgentDialog } from '../components/AttachAgentDialog';
import { TemplateHeaderNav } from './components/TemplateHeaderNav';
import { EditorTabs } from './components/EditorTabs';
import { useTemplateEditor } from './hooks/useTemplateEditor';
import { useVersionPolling } from './hooks/useVersionPolling';
import { Skeleton } from '@/components/ui/skeleton';
import useIsUserInGiga from '@/hooks/auth/useIsGigaEmployee';

interface PageProps {
  params: {
    template_id: string;
  };
}

const SharedPolicyEditorPage = ({ params }: PageProps) => {
  const router = useRouter();
  const { data: templatesData, isLoading: isLoadingTemplates } = useListTemplates();
  const templates = (templatesData || []) as SharedPolicyTemplate[];
  const template = templates.find((t) => t.id === params.template_id);

  const {
    data: versionsData,
    isLoading: isLoadingVersions,
    refetch: refetchVersions,
  } = useGetVersions(params.template_id);
  const versions = useMemo(() => (versionsData || []) as SharedPolicyVersion[], [versionsData]);

  // Version selection state
  const [selectedVersionView, setSelectedVersionView] = useState<'draft' | string>('draft');
  const isDraftView = selectedVersionView === 'draft';

  // Dialog state
  const [showAttachDialog, setShowAttachDialog] = useState(false);

  const isGigaEmployee = useIsUserInGiga();

  // Use extracted hooks
  const {
    editorBlocks,
    hasUnsavedEdits,
    editorKey,
    handleEditorChange,
    handleSaveDraft,
    handlePublish,
    isSaving,
    isPublishing,
  } = useTemplateEditor({
    template,
    templateId: params.template_id,
    isDraftView,
    onPublishSuccess: (versionId) => pollVersionComputed(versionId),
  });

  const { isComputingVersion, pollVersionComputed } = useVersionPolling({ refetchVersions });

  // Mutation for updating internal metadata
  const updateInternalMetadata = useUpdateVersionInternalMetadata();

  const handleUpdateInternalMetadata = async (
    versionId: string,
    summary?: string,
    scenarioPrompt?: string,
    runtimeConditionExpr?: string,
  ) => {
    await updateInternalMetadata.mutateAsync({
      version_id: versionId,
      summary,
      scenario_prompt: scenarioPrompt,
      runtime_condition_expr: runtimeConditionExpr,
    });
    await refetchVersions();
  };

  // Get selected version for display
  const selectedVersion = useMemo<SharedPolicyVersion | null>(() => {
    if (selectedVersionView === 'draft') return null;
    return versions.find((v) => v.id === selectedVersionView) || null;
  }, [versions, selectedVersionView]);

  // Get previous version for Changes tab
  const previousVersion = useMemo<SharedPolicyVersion | null>(() => {
    if (!selectedVersion) return null;
    const currentIndex = versions.findIndex((v) => v.id === selectedVersion.id);
    if (currentIndex === -1 || currentIndex === versions.length - 1) return null;
    return versions[currentIndex + 1];
  }, [selectedVersion, versions]);

  // Calculate character counts and diff for Changes tab (lazy loaded when needed)
  const [versionCharCounts, setVersionCharCounts] = useState<{
    previousText: string;
    currentText: string;
    charDiff: number;
  } | null>(null);

  // Load version diffs when needed (Changes tab)
  useEffect(() => {
    if (!selectedVersion || !previousVersion) {
      setVersionCharCounts(null);
      return;
    }

    let cancelled = false;

    const loadDiff = async () => {
      try {
        const { blocksToMarkdown } = await import('../utils');
        const previousText = await blocksToMarkdown(previousVersion.blocks_snapshot?.blocks || []);
        const currentText = await blocksToMarkdown(selectedVersion.blocks_snapshot?.blocks || []);

        if (!cancelled) {
          setVersionCharCounts({
            previousText,
            currentText,
            charDiff: currentText.length - previousText.length,
          });
        }
      } catch (error) {
        console.error('Failed to load version diff:', error);
        if (!cancelled) {
          setVersionCharCounts(null);
        }
      }
    };

    loadDiff();

    return () => {
      cancelled = true;
    };
  }, [selectedVersion, previousVersion]);

  // Computed values for agents
  const latestVersion = useMemo(() => versions[0] || null, [versions]);

  // Warn user about unsaved changes when leaving page
  useEffect(() => {
    if (!hasUnsavedEdits || !isDraftView) return;

    const handleBeforeUnload = (e: BeforeUnloadEvent) => {
      e.preventDefault();
      e.returnValue = '';
      return '';
    };

    window.addEventListener('beforeunload', handleBeforeUnload);

    return () => {
      window.removeEventListener('beforeunload', handleBeforeUnload);
    };
  }, [hasUnsavedEdits, isDraftView]);

  // Loading state
  if (isLoadingTemplates) {
    return (
      <div className="h-screen flex flex-col">
        <div className="border-b p-4">
          <Skeleton className="h-8 w-64" />
        </div>
        <div className="flex-1 flex p-6 gap-6">
          <div className="w-[300px] space-y-4">
            <Skeleton className="h-32 w-full" />
            <Skeleton className="h-64 w-full" />
          </div>
          <div className="flex-1">
            <Skeleton className="h-full w-full" />
          </div>
        </div>
      </div>
    );
  }

  // Template not found
  if (!template) {
    return (
      <div className="h-screen flex items-center justify-center">
        <div className="text-center space-y-4">
          <h2 className="text-2xl font-semibold">Template not found</h2>
          <p className="text-muted-foreground">
            The template you're looking for doesn't exist or you don't have access to it.
          </p>
          <Link href="/shared_policies">
            <Button>
              <ChevronLeft className="mr-2 h-4 w-4" />
              Back to Shared Policies
            </Button>
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="h-screen flex flex-col bg-muted/20">
      {/* Header */}
      <TemplateHeaderNav
        template={template}
        templates={templates}
        isDraftView={isDraftView}
        hasUnsavedEdits={hasUnsavedEdits}
        onSaveDraft={handleSaveDraft}
        onPublish={handlePublish}
        isSaving={isSaving}
        isPublishing={isPublishing}
        isComputingVersion={isComputingVersion}
        onNavigateToTemplate={(templateId) => {
          if (hasUnsavedEdits && isDraftView) {
            if (window.confirm('You have unsaved changes. Are you sure you want to leave?')) {
              router.push(`/shared_policies/${templateId}`);
            }
          } else {
            router.push(`/shared_policies/${templateId}`);
          }
        }}
      />

      {/* Main Content */}
      <div className="flex-1 overflow-hidden flex">
        {/* Left Sidebar: Metadata + Versions */}
        <div className="w-[420px] border-r border-border overflow-y-auto bg-background">
          <div className="px-6 py-4 space-y-6">
            <MetadataEditor
              template={template}
              showTeamAndType={true}
              draftRuntimeConditionExpr={template.draft_runtime_condition_expr}
            />

            <div className="h-px bg-border" />

            {/* Attached Agents Section */}
            <AttachedAgentsList
              template={template}
              latestVersion={latestVersion}
              onAttachClick={() => setShowAttachDialog(true)}
            />

            <div className="h-px bg-border" />

            <VersionTimeline
              versions={versions}
              selectedVersion={selectedVersionView}
              onSelectVersion={setSelectedVersionView}
              isLoadingVersions={isLoadingVersions}
              isComputingVersion={isComputingVersion}
              hasUnsavedDraftChanges={hasUnsavedEdits}
              showDraft={true}
            />
          </div>
        </div>

        {/* Right: Editor Tabs */}
        <EditorTabs
          isDraftView={isDraftView}
          selectedVersion={selectedVersion}
          previousVersion={previousVersion}
          versionCharCounts={versionCharCounts}
          editorBlocks={editorBlocks}
          editorKey={editorKey}
          onEditorChange={handleEditorChange}
          isGigaEmployee={isGigaEmployee}
          template={template}
          latestVersion={latestVersion}
          onUpdateInternalMetadata={isGigaEmployee ? handleUpdateInternalMetadata : undefined}
        />
      </div>

      {/* Attach Agent Dialog */}
      {template && (
        <AttachAgentDialog
          isOpen={showAttachDialog}
          onOpenChange={setShowAttachDialog}
          template={template}
          versions={versions}
        />
      )}
    </div>
  );
};

export default SharedPolicyEditorPage;
