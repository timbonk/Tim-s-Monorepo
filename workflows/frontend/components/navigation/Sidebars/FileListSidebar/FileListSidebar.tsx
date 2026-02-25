'use client';

import { createElement, useEffect, useState, useRef } from 'react';
import { Button } from '@/components/ui/button';
import {
  ChevronDown,
  ChevronRight,
  File,
  Folder,
  ArrowLeft,
  Component,
  Plus,
  Trash2,
  MoreHorizontal,
  Pencil,
  AlertCircle,
  CheckCheck,
  FileWarningIcon,
  WorkflowIcon,
  UserIcon,
  AlertTriangle,
  FileDiff,
  Download,
  BookCopy,
} from 'lucide-react';
import Link from 'next/link';
import { cn } from '@/lib/utils';
import { BodySmall, Icon, WithIcon } from '@/components/typography/brand';
import { stringToSentenceCase } from '@/lib/strings/stringToSentenceCase';
import { truncateString } from '@/lib/strings/truncateString';
import { useAtom, useAtomValue } from 'jotai';
import {
  selectedAgentAtom,
  activeFileAtom,
  isDevModeAtom,
  selectedChannelAtom,
} from '@/jotai/agents';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import {
  AgentDetailFiles,
  AgentMemoryStatusIndicator,
  SystemPromptStatus,
  ContradictionStatus,
  AgentType,
  Channel,
} from '@/app/(dashboard)/agents/types';
import { sidebarFolderIconsList } from '@/lists/agents/sidebarFolderIconsList';
import { APP_ROUTES } from '@/app/routes';
import { useRouter } from 'next/navigation';
import { useSyncFileListSidebarURL } from './hooks/syncFileListSidebarURL';
import { FileItem, FolderItem } from './types';
import { Switch } from '@/components/ui/switch';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
import useIsUserInGiga from '@/hooks/auth/useIsGigaEmployee';
import { ProgressBar } from '@/components/loaders/ProgressBar';
import { AgentMemoryStatus } from '@/app/(dashboard)/agents/detail/components/sidebar/sidebar/AgentMemoryStatusIndicator';
import { AgentLockedByIndicator } from '@/app/(dashboard)/agents/detail/components/sidebar/sidebar/AgentLockedByIndicator';
import SearchBar from './components/SearchBar';
import { useIsAgentLocked } from '@/app/(dashboard)/agents/hooks/useIsAgentLocked';
import { orgConfigsAtom } from '@/jotai/auth';
import { exportPoliciesMarkdownZip } from '@/app/(dashboard)/agents/utils/exportPolicies';

interface FileListSidebarProps {
  fileList: FolderItem[];
  header?: string;
  backButton?: {
    href: string;
    label: string;
    onClick?: () => void;
  };
  onFileSelect?: (folder: string, file: FileItem) => void;
  selectedFile?: { folder: string; file: string };
  isDevMode?: boolean;
  onAddFile?: (folderPath: string) => void;
  onDeleteFile?: (folderPath: string, fileName: string) => void;
  onEditFile?: (folderPath: string, fileName: string) => void;
  hasUnsavedChanges?: boolean;
}

const FileListSidebar = ({
  fileList,
  header,
  backButton,
  onFileSelect,
  selectedFile,
  isDevMode = false,
  onAddFile,
  onDeleteFile,
  onEditFile,
  hasUnsavedChanges = false,
}: FileListSidebarProps) => {
  const router = useRouter();
  const selectedAgent = useAtomValue(selectedAgentAtom);
  const channel = useAtomValue(selectedChannelAtom);
  const isAgentDisabled = useIsAgentLocked(selectedAgent);

  const [activeFile, setActiveFile] = useAtom(activeFileAtom);
  const [filteredFileList, setFilteredFileList] = useState<FolderItem[]>([]);
  const isInGiga = useIsUserInGiga();
  const [isDevModeState, setIsDevModeState] = useAtom(isDevModeAtom);
  const isDraft = selectedAgent?.is_draft || selectedAgent?.version == null;
  const orgConfigs = useAtomValue(orgConfigsAtom);

  const [expandedFolders, setExpandedFolders] = useState<Record<string, boolean>>(() => {
    const expanded: Record<string, boolean> = {};

    const setFolderExpanded = (folder: FolderItem, path: string = '') => {
      const folderPath = path ? `${path}/${folder.name}` : folder.name;
      expanded[folderPath] = true;

      // Recursively set nested folders
      folder?.folders?.forEach((nestedFolder) => {
        setFolderExpanded(nestedFolder, folderPath);
      });
    };

    // Initialize all folders as expanded
    fileList?.forEach((folder) => setFolderExpanded(folder));

    return expanded;
  });

  // Use the hook for URL synchronization
  useSyncFileListSidebarURL({
    selectedAgent,
    fileList,
    onFileSelect,
    setExpandedFolders,
  });

  const toggleFolder = (folderPath: string) => {
    setExpandedFolders((prev) => ({
      ...prev,
      [folderPath]: !prev[folderPath],
    }));
  };

  // Filter out dev-mode-only items if not in dev mode
  useEffect(() => {
    // Apply filters whenever fileList, isDevMode, or human_transfer_config.enabled changes
    const filtered = fileList
      .map((folder) => {
        // Filter out dev mode folders if we're not in dev mode
        if (folder.isDevModeOnly && !isDevMode) {
          return null;
        }

        // Create a deep copy to avoid mutating the original
        const folderCopy = JSON.parse(JSON.stringify(folder));
        return folderCopy;
      })
      .filter(Boolean) as FolderItem[]; // Remove null items and cast type

    setFilteredFileList(filtered);
  }, [fileList, isDevMode]);

  // Add a function to check if a folder has any files with diff changes
  const folderHasDiffChanges = (folder: FolderItem): boolean => {
    if (!isDraft) return false;
    // Check if any direct files have diff changes
    const filesWithChanges = folder.files?.some((file) => file.has_diff_changes);
    if (filesWithChanges) return true;

    // Check nested folders recursively
    return folder.folders?.some((nestedFolder) => folderHasDiffChanges(nestedFolder)) || false;
  };

  // Add a function to check if a file has any contradictions
  const fileHasContradictions = (folderPath: string, fileName: string): boolean => {
    if (!selectedAgent?.policies?.contradictions?.contradictions || !isDraft) return false;

    return selectedAgent.policies.contradictions.contradictions.some((contradiction) =>
      contradiction.contradicting_facts.some(
        (fact) =>
          fact.scenario_name === fileName ||
          (fact.scenario_name === AgentDetailFiles.BRAND + '_template' &&
            fileName.toLowerCase() === AgentDetailFiles.BRAND) ||
          (fact.scenario_name === AgentDetailFiles.RULES + '_template' &&
            fileName === AgentDetailFiles.RULES),
      ),
    );
  };

  // Add this function after the fileHasContradictions function
  const fileHasDiffs = (folderPath: string, fileName: string): boolean => {
    if (!selectedAgent?.policies?.diffs || !isDraft) return false;

    return selectedAgent.policies.diffs.some(
      (diff) => `${diff.folder}_${diff.file}` === `${folderPath}_${fileName}`,
    );
  };

  // Recursive function to render folders and their contents
  const renderFolder = (folder: FolderItem, path: string = '', isFirstFolder: boolean = false) => {
    // Current folder path
    const folderPath = path ? `${path}/${folder.name}` : folder.name;

    // Check if this is a nested folder (has a path)
    const isNestedFolder = path !== '';

    // Check if this is inside the policies folder
    const isInsidePolicies = folderPath.startsWith('policies') || path.startsWith('policies');

    // Filter out dev-mode-only files if not in dev mode
    // Also filter out files that don't match the agent type
    const filteredFiles =
      folder.files?.filter((file) => {
        // Check dev mode
        const passesDevMode = !file.isDevModeOnly || isDevMode;

        // Check medium/agent type match
        const agentTypeForMedium =
          selectedAgent?.agent_type === AgentType.MULTI_MODAL
            ? channel === Channel.VOICE
              ? AgentType.VOICE
              : AgentType.CHAT
            : selectedAgent?.agent_type;

        const passesMediumCheck =
          !file.medium || !selectedAgent || file.medium.includes(String(agentTypeForMedium));

        return passesDevMode && passesMediumCheck;
      }) || [];

    // Filter out dev-mode-only nested folders if not in dev mode
    const filteredNestedFolders =
      folder.folders?.filter((nestedFolder) => !nestedFolder.isDevModeOnly || isDevMode) || [];

    // Find the matching folder icon from the list
    const folderIconItem = sidebarFolderIconsList.find(
      (sidebarFolder) => sidebarFolder.name.toLowerCase() === folder.name.toLowerCase(),
    );

    // Use the icon if found, otherwise use default Folder icon
    const folderIcon = folderIconItem ? (
      createElement(folderIconItem.icon, {
        style: folderIconItem.bgColor
          ? {
              color: folderIconItem.fgColor,
              height: '18px',
              width: '18px',
              padding: '2px',
              borderRadius: '4px',
            }
          : undefined,
      })
    ) : (
      <Folder size={18} />
    );

    const isFolderExpandable = filteredFiles.length !== 0;
    const isPoliciesFolder = folder.name.toLowerCase() === 'policies';

    const displayName = folder.name === 'supporting_docs' ? 'Supporting docs' : folder.name;

    const hasContradictionsOrStatus =
      (selectedAgent?.policies?.contradictions?.contradictions?.length ?? 0) > 0 ||
      selectedAgent?.policies?.system_prompt_status !== SystemPromptStatus.NONE;
    const searchBarMargin = hasContradictionsOrStatus ? 'mt-2' : 'mt-0';
    const shouldPullUp = isFirstFolder && isPoliciesFolder && !hasContradictionsOrStatus;

    return (
      <div key={folderPath} className={shouldPullUp ? '-mt-2' : ''}>
        {isPoliciesFolder && selectedAgent && (
          <div className={`flex items-center w-full ${searchBarMargin} mb-2`}>
            <SearchBar selectedAgent={selectedAgent} />
          </div>
        )}

        <div className="flex items-center w-full text-sm font-medium rounded-md justify-between">
          <button
            className={cn(
              'flex items-center text-secondary pr-2 min-w-full',
              `${isFolderExpandable && 'hover:text-primary rounded-md hover:bg-hover'}`,
            )}
            onClick={() => toggleFolder(folderPath)}
            disabled={!isFolderExpandable}
          >
            <WithIcon icon={folderIcon} className="w-full p-1">
              <BodySmall
                className={cn(
                  'truncate font-semibold',
                  folderHasDiffChanges(folder) && !expandedFolders[folderPath]
                    ? 'max-w-[110px]'
                    : 'max-w-[150px]',
                )}
              >
                {stringToSentenceCase(
                  truncateString({
                    str: displayName,
                    length:
                      folderHasDiffChanges(folder) && !expandedFolders[folderPath]
                        ? 15
                        : isInsidePolicies
                          ? 20
                          : 25,
                  }),
                )}
              </BodySmall>
              {isFolderExpandable && (
                <Icon icon={expandedFolders[folderPath] ? <ChevronDown /> : <ChevronRight />} />
              )}
              {folderHasDiffChanges(folder) && !expandedFolders[folderPath] && (
                <Icon icon={<AlertCircle className="h-3 w-3 text-red-500 ml-1 flex-shrink-0" />} />
              )}
            </WithIcon>
          </button>

          {/* Add file button if folder supports it */}
          {folder.canAddFiles && onAddFile && (
            <Button
              variant="ghost"
              size="icon"
              className="h-6 w-6 pl-0.5 right-[22px] relative"
              onClick={(e) => {
                e.stopPropagation();
                onAddFile(folderPath);
              }}
              title="Add new file"
              disabled={isAgentDisabled || (selectedAgent?.policies?.diffs?.length ?? 0) > 0}
            >
              <Plus size={14} />
            </Button>
          )}

          {/* Download Policies markdown (SOPs) */}
          {isPoliciesFolder && (orgConfigs?.is_policies_markdown_export_enabled || isInGiga) && (
            <Button
              variant="ghost"
              size="icon"
              className="h-5 w-5 p-0 right-[20px] relative"
              onClick={(e) => {
                e.stopPropagation();
                if (selectedAgent) {
                  exportPoliciesMarkdownZip(selectedAgent);
                }
              }}
              title="Download SOPs"
            >
              <Download className="h-3 w-3" />
            </Button>
          )}
        </div>

        {expandedFolders[folderPath] && (
          <div className="pl-[18px] space-y-1">
            {/* Render nested folders first */}
            {filteredNestedFolders.map((nestedFolder) =>
              renderFolder(nestedFolder, folderPath, false),
            )}

            {/* Render files after folders */}
            {filteredFiles.map((file) => {
              const displayName = file.name === 'system_prompt' ? 'Settings' : file.name;

              return (
                <div
                  key={`${folderPath}/${file.name}`}
                  className={cn(
                    'flex items-center justify-between group relative',
                    isNestedFolder && 'pl-0.5', // Add margin only to files in nested folders
                  )}
                >
                  <button
                    className={cn(
                      'flex items-center w-full text-sm p-1 rounded-md hover:bg-hover',
                      // Check both selectedFile prop and activeFile atom
                      (selectedFile?.folder === folderPath && selectedFile?.file === file.name) ||
                        (activeFile.folder === folderPath && activeFile.file === file.name)
                        ? 'bg-hover text-primary'
                        : 'text-secondary hover:text-primary',
                    )}
                    onClick={(e) => {
                      e.preventDefault();
                      e.stopPropagation();
                      if (onFileSelect) {
                        onFileSelect(folderPath, file);

                        if (!selectedAgent) return;
                        router.push(
                          APP_ROUTES.AGENTS.DETAIL.TAB(
                            folderPath + '_' + file.name,
                            selectedAgent.id,
                          ),
                        );
                      }
                    }}
                  >
                    <WithIcon
                      icon={
                        file.is_shared ? (
                          <BookCopy />
                        ) : file.type === 'markdown' ? (
                          <File />
                        ) : (
                          <Component />
                        )
                      }
                      className="pl-1 w-full"
                      iconSize="sm"
                    >
                      <TooltipProvider delayDuration={300}>
                        <Tooltip>
                          <TooltipTrigger asChild>
                            <div>
                              <BodySmall
                                className={cn(
                                  'truncate font-semibold',
                                  (file.has_diff_changes ||
                                    fileHasContradictions(folderPath, displayName) ||
                                    fileHasDiffs(folderPath, file.name)) &&
                                    isDraft
                                    ? 'max-w-[110px]'
                                    : 'max-w-[150px]',
                                )}
                              >
                                {stringToSentenceCase(
                                  truncateString({
                                    str: displayName,
                                    length:
                                      isDraft &&
                                      (file.has_diff_changes ||
                                        fileHasContradictions(folderPath, displayName) ||
                                        fileHasDiffs(folderPath, file.name))
                                        ? 15
                                        : isInsidePolicies
                                          ? 20
                                          : 25,
                                  }),
                                )}
                              </BodySmall>
                            </div>
                          </TooltipTrigger>
                          {(file.has_diff_changes ||
                            (fileHasContradictions(folderPath, displayName) &&
                              displayName?.length > 15) ||
                            fileHasDiffs(folderPath, file.name) ||
                            displayName?.length > (isInsidePolicies ? 20 : 25)) && (
                            <TooltipContent side="top" className="z-[100] border">
                              {stringToSentenceCase(displayName)}
                            </TooltipContent>
                          )}
                        </Tooltip>
                      </TooltipProvider>
                      {isDraft &&
                        (file.has_diff_changes ||
                          fileHasContradictions(folderPath, displayName)) && (
                          <AlertTriangle className="h-3 w-3 text-yellow-400 ml-1 flex-shrink-0" />
                        )}
                      {isDraft && fileHasDiffs(folderPath, file.name) && (
                        <FileDiff className="h-3 w-3 text-yellow-400 ml-1 flex-shrink-0" />
                      )}
                    </WithIcon>
                  </button>

                  {/* Delete button for files that can be deleted */}
                  {file.canDelete && (
                    <DropdownMenu>
                      <DropdownMenuTrigger asChild>
                        <Button
                          variant="ghost"
                          size="icon"
                          className="h-6 w-6 p-0 absolute right-0"
                          onClick={(e) => e.stopPropagation()}
                          disabled={
                            isAgentDisabled || (selectedAgent?.policies?.diffs?.length ?? 0) > 0
                          }
                        >
                          <MoreHorizontal className="h-4 w-4" />
                        </Button>
                      </DropdownMenuTrigger>
                      <DropdownMenuContent align="end">
                        {!file.is_shared && (
                          <DropdownMenuItem
                            onClick={(e) => {
                              e.stopPropagation();
                              onEditFile?.(folderPath, file.name);
                            }}
                            disabled={isAgentDisabled}
                          >
                            <Pencil className="h-4 w-4 mr-2" />
                            Edit
                          </DropdownMenuItem>
                        )}
                        {file.canDelete && (
                          <DropdownMenuItem
                            className="text-destructive"
                            onClick={(e) => {
                              e.stopPropagation();
                              onDeleteFile?.(folderPath, file.name);
                            }}
                            disabled={isAgentDisabled}
                          >
                            <Trash2 className="h-4 w-4 mr-2" />
                            {file.is_shared ? 'Detach' : 'Delete'}
                          </DropdownMenuItem>
                        )}
                      </DropdownMenuContent>
                    </DropdownMenu>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    );
  };

  return (
    <div className="w-64 bg-background flex flex-col h-screen overflow-hidden border-r border-border">
      {backButton && (
        <div className="mb-0 pt-2 border-b">
          <div className="flex items-center justify-between pt-0 pb-1 px-2">
            <Link
              href={backButton.href}
              className="flex items-center group hover:text-primary flex-1"
              onClick={(e) => {
                if (backButton.onClick) {
                  e.preventDefault();
                  backButton.onClick();
                }
              }}
            >
              <Button
                variant="ghost"
                size="icon"
                className="h-10 w-10 font-semibold group-hover:text-primary"
              >
                <ArrowLeft size={20} />
              </Button>
              <span className="text-sm text-secondary group-hover:text-primary transition-colors">
                {backButton.label}
              </span>
            </Link>
          </div>
        </div>
      )}

      {/* Display loader and status when policy questions are processing */}
      {selectedAgent?.policies?.system_prompt_status === SystemPromptStatus.PROCESSING ? (
        <div>
          <div className="px-4 py-2 items-center text-blue-500 bg-blue-500/10 cursor-default">
            <BodySmall>Reviewing policy changes...</BodySmall>
            <ProgressBar
              color="bg-blue-500"
              className="mt-1 w-full mr-12"
              duration={300000}
              startProgress={3000}
            />
          </div>
        </div>
      ) : selectedAgent?.policies?.system_prompt_status &&
        [SystemPromptStatus.COMPLETED, SystemPromptStatus.COMPLETED_SEEN].includes(
          selectedAgent.policies.system_prompt_status as SystemPromptStatus,
        ) &&
        selectedAgent?.policies?.contradiction_status === ContradictionStatus.PROCESSING ? (
        <div className="px-4 py-2 items-center text-green-500 bg-green-500/10 cursor-default">
          <BodySmall>Agent updated, checking contradictions...</BodySmall>
          <ProgressBar
            color="bg-green-500"
            className="mt-1 w-full mr-12"
            duration={120000}
            startProgress={1000}
          />
        </div>
      ) : (selectedAgent?.policies?.contradictions?.contradictions?.length ?? 0) > 0 &&
        isDraft &&
        (selectedAgent?.policies?.diffs?.length ?? 0) === 0 ? (
        <TooltipProvider delayDuration={0}>
          <Tooltip>
            <TooltipTrigger asChild>
              <div className="px-4 py-2 flex items-center text-yellow-400 bg-yellow-500/20 cursor-default mb-2">
                <AlertTriangle size={12} className="mr-2" />
                <BodySmall>Contradictions discovered</BodySmall>
              </div>
            </TooltipTrigger>
            <TooltipContent side="bottom" className="mx-4 z-[100] border py-1 px-2 max-w-[250px]">
              <BodySmall>
                Contradicting policies were discovered and may lead to inconsistent responses. We
                recommend updating policies marked with the alert icon and rebuilding this agent
                before proceeding further.
              </BodySmall>
            </TooltipContent>
          </Tooltip>
        </TooltipProvider>
      ) : selectedAgent?.policies?.system_prompt_status &&
        [SystemPromptStatus.COMPLETED, SystemPromptStatus.COMPLETED_SEEN].includes(
          selectedAgent.policies.system_prompt_status as SystemPromptStatus,
        ) &&
        (selectedAgent?.policies?.contradictions?.contradictions?.length ?? 0) === 0 ? (
        <div className="px-4 py-2 flex items-center text-green-500 bg-green-500/10 cursor-default">
          <CheckCheck size={12} className="mr-2" />
          <BodySmall>Updated agent</BodySmall>
        </div>
      ) : selectedAgent?.policies?.system_prompt_status === SystemPromptStatus.ERROR ? (
        <TooltipProvider delayDuration={0}>
          <Tooltip defaultOpen>
            <TooltipTrigger asChild>
              <div className="px-4 py-2 flex items-center text-red-500 bg-red-500/10 cursor-default">
                <FileWarningIcon size={12} className="mr-2" />
                <BodySmall>Failed to update agent</BodySmall>
              </div>
            </TooltipTrigger>
            <TooltipContent side="bottom" className="mx-4 z-[100] border py-1 px-2 max-w-[300px]">
              <BodySmall>
                Please try making a change to trigger autosave, rebuilding the agent, or contacting
                a member of the Giga team for assistance
              </BodySmall>
            </TooltipContent>
          </Tooltip>
        </TooltipProvider>
      ) : selectedAgent?.policies?.system_prompt_status ===
        SystemPromptStatus.PENDING_POLICY_QUESTIONS ? (
        <div
          className="px-4 py-2 flex items-center text-yellow-500 bg-yellow-500/10 cursor-pointer"
          onClick={() => {
            if (isAgentDisabled) {
              return;
            }
            setActiveFile({ folder: '', file: 'policy_questions', section: '' });
          }}
        >
          <FileWarningIcon size={12} className="mr-2" />
          <BodySmall>Clarification questions</BodySmall>
        </div>
      ) : selectedAgent?.policies?.system_prompt_status ===
        SystemPromptStatus.REVIEWING_POLICY_ANSWERS ? (
        <div className="px-4 py-2 items-center text-blue-500 bg-blue-500/10 cursor-default">
          <BodySmall>Reviewing policy answers...</BodySmall>
          <ProgressBar color="bg-blue-500" className="mt-1 w-full mr-12" duration={180000} />
        </div>
      ) : selectedAgent?.policies?.system_prompt_status ===
        SystemPromptStatus.PENDING_MARKDOWN_DIFFS ? (
        <div className="px-4 py-2 flex items-center text-yellow-500 bg-yellow-500/10 cursor-default">
          <FileWarningIcon size={12} className="mr-2" />
          <BodySmall>Pending markdown diffs</BodySmall>
        </div>
      ) : (selectedAgent?.policies?.diffs?.length ?? 0) > 0 && isDraft ? (
        <TooltipProvider delayDuration={0}>
          <Tooltip>
            <TooltipTrigger asChild>
              <div className="px-4 py-2 flex items-center text-yellow-400 bg-yellow-500/20 cursor-default mb-2">
                <FileDiff size={12} className="mr-2" />
                <BodySmall>Suggestions discovered</BodySmall>
              </div>
            </TooltipTrigger>
            <TooltipContent side="bottom" className="mx-4 z-[100] border py-1 px-2 max-w-[250px]">
              <BodySmall>
                Suggestions were discovered and may increase agent performance. You must approve or
                reject suggestions before editing policies or publishing agents.
              </BodySmall>
            </TooltipContent>
          </Tooltip>
        </TooltipProvider>
      ) : null}
      <div className="px-2 flex flex-col flex-grow overflow-hidden">
        <div className="flex-1 overflow-y-auto pr-3 -mr-3">
          <div className="pb-2 pt-4">
            {filteredFileList.map((folder, index) => renderFolder(folder, '', index === 0))}
          </div>
        </div>

        {/* Dev mode switch at the bottom */}
        <div className="mt-auto border-t py-2 px-3">
          <TooltipProvider delayDuration={0}>
            <Tooltip>
              <TooltipTrigger asChild>
                <div className="py-2">
                  <AgentMemoryStatus status={selectedAgent?.agent_memory_status} />
                </div>
              </TooltipTrigger>
              <TooltipContent side="top" className="px-3 py-1.5 border max-w-[250px]">
                {selectedAgent?.policies?.has_policy_changes
                  ? 'Rebuild this agent to get its current available memory.'
                  : !selectedAgent?.agent_memory_status
                    ? 'Agent memory status is processing.'
                    : selectedAgent.agent_memory_status === AgentMemoryStatusIndicator.FULL
                      ? 'Agent memory is overloaded. Consider reducing the complexity of your policies.'
                      : selectedAgent.agent_memory_status === AgentMemoryStatusIndicator.LOW
                        ? 'Agent memory is running low. Monitor for potential issues.'
                        : 'Agent memory usage is optimal.'}
              </TooltipContent>
            </Tooltip>
          </TooltipProvider>
          {/* Agent Locked By Indicator */}
          {selectedAgent && (
            <div className="mb-2">
              <AgentLockedByIndicator agent={selectedAgent} />
            </div>
          )}
          {isInGiga && (
            <div>
              <TooltipProvider delayDuration={0}>
                <Tooltip>
                  <TooltipTrigger asChild>
                    <div className="flex items-center justify-between gap-2 py-1.5 rounded-lg mt-2">
                      <div className="flex items-center gap-2">
                        {isDevModeState ? (
                          <WorkflowIcon className="h-4 w-4 text-blue-400" />
                        ) : (
                          <UserIcon className="h-4 w-4 text-muted-foreground" />
                        )}
                        <BodySmall>Dev Mode</BodySmall>
                      </div>
                      <Switch
                        disabled={hasUnsavedChanges}
                        checked={isDevModeState}
                        onCheckedChange={setIsDevModeState}
                        className="data-[state=checked]:bg-blue-400"
                      />
                    </div>
                  </TooltipTrigger>
                  <TooltipContent side="top" className="px-3 py-1.5 border">
                    {isDevModeState
                      ? 'Turn off dev mode'
                      : `${hasUnsavedChanges ? ' Save your changes or refresh the browser to switch to dev mode.' : 'Turn on dev mode'}`}
                  </TooltipContent>
                </Tooltip>
              </TooltipProvider>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default FileListSidebar;
