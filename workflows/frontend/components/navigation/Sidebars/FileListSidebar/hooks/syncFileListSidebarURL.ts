import { useEffect } from 'react';
import { usePathname, useRouter, useSearchParams } from 'next/navigation';
import { useAtom, useAtomValue } from 'jotai';
import { activeFileAtom, isDevModeAtom, selectedChannelAtom } from '@/jotai/agents';
import {
  AgentDetailFiles,
  AgentDetailFolders,
  AgentType,
  Channel,
} from '@/app/(dashboard)/agents/types';
import { validFoldersAndFiles } from '@/lists/agents/validSidebarFoldersAndFiles';
import { FileItem, FolderItem } from '../types';
import { AGENTS_DETAIL } from '@/constants/apis.ts/internal-routes/agents';
import { AGENTS_API_ROUTE } from '@/constants/apis.ts/internal-routes/routes';

interface UseSyncFileListSidebarURLProps {
  selectedAgent: any;
  fileList: FolderItem[];
  onFileSelect?: (folder: string, file: FileItem) => void;
  setExpandedFolders: (updater: (prev: Record<string, boolean>) => Record<string, boolean>) => void;
}

export const useSyncFileListSidebarURL = ({
  selectedAgent,
  fileList,
  onFileSelect,
  setExpandedFolders,
}: UseSyncFileListSidebarURLProps) => {
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const [activeFile, setActiveFile] = useAtom(activeFileAtom);
  const isDevMode = useAtomValue(isDevModeAtom);
  const router = useRouter();
  const [channel] = useAtom(selectedChannelAtom);

  const selectedAgentId = selectedAgent?.id;
  const selectedAgentType = selectedAgent?.agent_type;

  useEffect(() => {
    // Only run this if we have a selected agent
    if (!selectedAgentId) return;

    const agentId = searchParams.get('agentId');
    const section = searchParams.get('section');

    // Check if we're on an agent detail page with a section parameter
    if (
      pathname.includes(`/${AGENTS_API_ROUTE}/${AGENTS_DETAIL}`) &&
      agentId === selectedAgentId &&
      section
    ) {
      // Default folder and file names
      const defaultFolder = AgentDetailFolders.POLICIES;
      const defaultFile = AgentDetailFiles.RULES;
      const defaultFullPath = defaultFolder + '_' + defaultFile;

      let finalFolder = defaultFolder;
      let finalFile = defaultFile;
      let shouldUseDefault = false;

      // Handle special case for "policies/scenarios" folder
      if (section.startsWith(AgentDetailFolders.POLICY_SCENARIOS + '_')) {
        finalFolder = AgentDetailFolders.POLICY_SCENARIOS;
        finalFile = section.substring(
          (AgentDetailFolders.POLICY_SCENARIOS + '_').length,
        ) as AgentDetailFiles;
        // Handle special case for "policies/supporting_docs" folder
      } else if (section.startsWith(AgentDetailFolders.POLICY_SUPPORTING_DOCS + '_')) {
        finalFolder = AgentDetailFolders.POLICY_SUPPORTING_DOCS;
        finalFile = section.substring(
          (AgentDetailFolders.POLICY_SUPPORTING_DOCS + '_').length,
        ) as AgentDetailFiles;
      } else {
        // Check if the section matches any of the valid fullPaths
        const validMatch = validFoldersAndFiles.find((item) => item.fullPath === section);

        // If a valid match is found, use the folder and file from the valid match; otherwise, fall back to defaults
        if (validMatch) {
          // Check if this is a dev-mode-only file but dev mode is off
          if (validMatch.isDevModeOnly && !isDevMode) {
            shouldUseDefault = true;
          }
          // Check if the agent type is compatible with this file
          else if (validMatch.agent_types && selectedAgentType) {
            const effectiveType =
              selectedAgentType === AgentType.MULTI_MODAL
                ? channel === Channel.VOICE
                  ? AgentType.VOICE
                  : AgentType.CHAT
                : selectedAgentType;
            if (!validMatch.agent_types.includes(effectiveType)) {
              shouldUseDefault = true;
            } else {
              finalFolder = validMatch.folder;
              finalFile = validMatch.file as AgentDetailFiles;
            }
          } else {
            // No agent_types constraint; accept match
            finalFolder = validMatch.folder;
            finalFile = validMatch.file as AgentDetailFiles;
          }
        }
      }

      // If we should use default, reset to default values and update URL
      if (shouldUseDefault) {
        finalFolder = defaultFolder;
        finalFile = defaultFile;

        // Update the URL to reflect the default section
        const params = new URLSearchParams(searchParams.toString());
        const currentSection = params.get('section');
        if (currentSection !== defaultFullPath) {
          params.set('section', defaultFullPath);
          // Use replace to avoid adding to browser history
          router.replace(`${pathname}?${params.toString()}`, { scroll: false });
        }
      }

      // Find the matching file in our file list
      let fileFound = false;

      // Helper function to recursively search for the file
      const findFileInFolders = (folders: FolderItem[], path: string = '') => {
        for (const folder of folders) {
          const currentPath = path ? `${path}/${folder.name}` : folder.name;

          // Check if this is the right folder
          if (currentPath === finalFolder) {
            // Look for the file in this folder
            const matchingFile = folder.files?.find((file) => file.name === finalFile);
            if (matchingFile) {
              // Set the active file
              setActiveFile({
                folder: finalFolder,
                file: finalFile,
                section: '',
              });
              // If onFileSelect is provided, call it
              if (onFileSelect) {
                onFileSelect(finalFolder, matchingFile);
              }
              fileFound = true;
              return true;
            }
          }

          // Recursively check nested folders
          if (folder.folders && folder.folders.length > 0) {
            if (findFileInFolders(folder.folders, currentPath)) {
              return true;
            }
          }
        }
        return false;
      };

      // Try to find the file in the folder structure
      findFileInFolders(fileList);

      // Make sure the folder is expanded if the file was found
      if (fileFound) {
        setExpandedFolders((prev) => ({
          ...prev,
          [finalFolder]: true,
        }));
      }
    }
  }, [
    selectedAgentId,
    selectedAgentType,
    fileList,
    pathname,
    searchParams,
    isDevMode,
    router,
    channel,
  ]);
};
