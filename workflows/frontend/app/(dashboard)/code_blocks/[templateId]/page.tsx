'use client';

import { useState, useCallback, useEffect } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { withProtectedRoute } from '@/hooks/auth/withProtectedRoute';
import { AuthRole } from '@/types/auth';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Card } from '@/components/ui/card';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
import { ChevronLeft, Plus, Code2, GitBranch, History } from 'lucide-react';
import { AnimatePresence, motion } from 'framer-motion';
import { cn } from '@/lib/utils';
import { CODE_KIND_LABELS } from '../constants';
import { sortVersionsDraftFirst } from '@/lib/versions/compareVersions';
import AddVersionDialog from '../components/dialogs/add-version-dialog';
import CodeDisplay from './components/code-display';
import VersionHistory from './components/version-history';
import Loading from '@/app/components/base/loading';
import {
  useSharedCodeTemplate,
  useSharedCodeVersions,
  usePublishVersion,
  useForkVersion,
} from './page.state';

const CodeBlockTemplateDetailPage = () => {
  const params = useParams<{ templateId: string }>();
  const router = useRouter();
  const templateId = String(params?.templateId || '');

  const [selectedVersionId, setSelectedVersionId] = useState<string | null>(null);
  const [isHistoryOpen, setIsHistoryOpen] = useState(false);
  const [isAddOpen, setIsAddOpen] = useState(false);

  // Fetch template metadata
  const {
    data: templateData,
    isLoading: isLoadingTemplate,
    isFetching: isFetchingTemplate,
  } = useSharedCodeTemplate(templateId);

  // Fetch all versions
  const {
    data: versionsData,
    isLoading: isLoadingVersions,
    isFetching: isFetchingVersions,
    refetch,
  } = useSharedCodeVersions(templateId);

  const versions = versionsData?.results || [];
  const selectedVersion = versions.find((v) => v.id === selectedVersionId);

  // Mutations
  const publishMutation = usePublishVersion();
  const forkMutation = useForkVersion(templateId, selectedVersion);

  // Select latest version by default
  useEffect(() => {
    if (versions.length > 0 && !selectedVersionId) {
      const sortedVersions = sortVersionsDraftFirst(versions);
      setSelectedVersionId(sortedVersions[0].id);
    }
  }, [versions, selectedVersionId]);

  // Handle fork success - select newly created version
  useEffect(() => {
    if (forkMutation.isSuccess && forkMutation.data?.id) {
      setSelectedVersionId(forkMutation.data.id);
    }
  }, [forkMutation.isSuccess, forkMutation.data]);

  const handlePublishCurrentVersion = useCallback(() => {
    if (selectedVersion && selectedVersion.is_draft) {
      publishMutation.mutate(templateId);
    }
  }, [selectedVersion, publishMutation, templateId]);

  const kindLabel = templateData?.kind ? CODE_KIND_LABELS[templateData.kind] : undefined;

  // Show global loading animation while awaiting initial data to avoid empty-state flash
  const isInitialLoading =
    isLoadingVersions ||
    isLoadingTemplate ||
    (!versionsData && (isFetchingVersions || isFetchingTemplate));

  if (isInitialLoading) {
    return (
      <div className="flex justify-center items-center h-screen">
        <Loading type="app" />
      </div>
    );
  }

  return (
    <div className="flex w-full h-screen bg-background-secondary overflow-hidden">
      {/* Main Content Area */}
      <div className="flex-1 min-w-0 flex flex-col p-2">
        <Card className="flex-1 rounded-lg border-none shadow-sm bg-background overflow-hidden flex flex-col">
          {/* Header */}
          <div className="border-b border-border/50 bg-gradient-to-r from-background to-muted/5">
            <div className="px-6 py-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <Button
                    variant="ghost"
                    size="icon"
                    aria-label="Back to Shared Code"
                    onClick={() => router.push('/code_blocks')}
                    className="border border-border/50 hover:border-border hover:bg-muted/50 transition-all"
                  >
                    <ChevronLeft className="h-4 w-4" />
                  </Button>
                  <div className="p-2 rounded-lg bg-primary/10">
                    <Code2 className="h-5 w-5 text-primary" />
                  </div>
                  <h1 className="text-xl font-semibold text-foreground">
                    {templateData?.name || 'Shared Code'}
                  </h1>
                  {kindLabel && (
                    <Badge
                      variant="outline"
                      className="border-primary/20 bg-primary/5 text-primary"
                    >
                      {kindLabel}
                    </Badge>
                  )}
                  {templateData?.is_active === false && (
                    <Badge variant="destructive" className="bg-red-500/90 hover:bg-red-600/90">
                      Inactive
                    </Badge>
                  )}
                </div>
                <div className="flex items-center gap-2">
                  <Button
                    size="sm"
                    onClick={() => forkMutation.mutate()}
                    disabled={!selectedVersion || forkMutation.isPending}
                    className="flex items-center gap-1.5 bg-background-secondary hover:bg-hover text-foreground dark:text-foreground border border-border shadow-sm hover:shadow-md transition-all"
                    title={
                      selectedVersion
                        ? selectedVersion.is_draft
                          ? 'Fork draft to new draft'
                          : `Fork v${selectedVersion.version} to new draft`
                        : 'Select a version to fork'
                    }
                  >
                    <GitBranch className="h-4 w-4" />
                    {forkMutation.isPending ? 'Forking...' : 'Fork Draft'}
                  </Button>
                  {selectedVersion?.is_draft && (
                    <Button
                      size="sm"
                      onClick={handlePublishCurrentVersion}
                      className="bg-primary hover:bg-primary/90 text-input-secondary border-0 shadow-md hover:shadow-lg transition-all font-medium"
                    >
                      Publish Version
                    </Button>
                  )}
                  <Button
                    size="sm"
                    onClick={() => setIsAddOpen(true)}
                    className="flex items-center gap-1.5 bg-background-secondary hover:bg-hover text-foreground dark:text-foreground border border-border shadow-sm hover:shadow-md transition-all"
                  >
                    <Plus className="h-4 w-4" />
                    Add Version
                  </Button>
                  <div className="w-px h-6 bg-border/50 mx-1" />
                  <TooltipProvider>
                    <Tooltip>
                      <TooltipTrigger asChild>
                        <Button
                          variant="ghost"
                          size="icon"
                          onClick={() => setIsHistoryOpen(!isHistoryOpen)}
                          className={cn(
                            'relative w-8 h-8 transition-all duration-200 hover:bg-hover',
                            isHistoryOpen
                              ? 'bg-hover text-primary hover:text-primary/90'
                              : 'text-muted-foreground hover:text-foreground',
                          )}
                        >
                          <History className="h-4 w-4" />
                        </Button>
                      </TooltipTrigger>
                      <TooltipContent>
                        {isHistoryOpen ? 'Hide version history' : 'Show version history'}
                      </TooltipContent>
                    </Tooltip>
                  </TooltipProvider>
                </div>
              </div>
            </div>
          </div>

          {/* Code Display */}
          <div className="flex-1 overflow-hidden flex flex-col min-h-0 px-6 py-6">
            {selectedVersion ? (
              <CodeDisplay
                version={selectedVersion}
                template={templateData || undefined}
                isLoading={isLoadingVersions}
                onUpdated={() => {
                  refetch();
                }}
              />
            ) : isLoadingVersions ? (
              <div className="h-full flex items-center justify-center">
                <Loading type="app" />
              </div>
            ) : (
              <div className="h-full flex flex-col items-center justify-center">
                <div className="p-4 rounded-full bg-muted/30 mb-4">
                  <Code2 className="h-12 w-12 text-muted-foreground/40" />
                </div>
                <p className="text-lg font-medium text-muted-foreground">No versions found</p>
                <p className="text-sm text-muted-foreground/60 mt-1">
                  Create your first version to get started
                </p>
              </div>
            )}
          </div>
        </Card>
      </div>

      {/* Version History Sidebar */}
      <AnimatePresence>
        {isHistoryOpen && (
          <motion.div
            initial={{ width: 0, opacity: 0 }}
            animate={{ width: 360, opacity: 1 }}
            exit={{ width: 0, opacity: 0 }}
            transition={{ type: 'spring', stiffness: 300, damping: 30 }}
            className="border-l border-border/50 bg-background overflow-hidden"
          >
            <div className="w-[360px] h-full">
              <VersionHistory
                versions={versions}
                selectedVersionId={selectedVersionId || ''}
                onVersionSelect={setSelectedVersionId}
                onClose={() => setIsHistoryOpen(false)}
              />
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Add Version Dialog */}
      <AddVersionDialog
        isOpen={isAddOpen}
        onClose={() => setIsAddOpen(false)}
        templateId={templateId}
        onCreated={() => {
          setIsAddOpen(false);
          refetch();
        }}
      />
    </div>
  );
};

export default withProtectedRoute(CodeBlockTemplateDetailPage, AuthRole.MEMBER);
