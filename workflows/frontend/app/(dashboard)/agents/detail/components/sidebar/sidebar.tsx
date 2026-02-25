'use client';

import { APP_ROUTES } from '@/app/routes';
import FileListSidebar from '@/components/navigation/Sidebars/FileListSidebar/FileListSidebar';
import { agentDefaultFileList } from '@/lists/agents/agentDetailDefaultFileList';
import { useAtom, useAtomValue } from 'jotai';
import {
  activeFileAtom,
  isDevModeAtom,
  selectedAgentAtom,
  selectedChannelAtom,
} from '@/jotai/agents';
import { useEffect, useState, useMemo, useCallback } from 'react';
import { Input } from '@/components/ui/input';
import { sidebarBackStateStorageAtom } from '@/jotai/navigation';
import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
} from '@/components/ui/dialog';
import { toast } from 'sonner';
import { NEW_SCENARIO_POLICY } from '../../markdown/newScenarioPolicy';
import { BlockNote, ScenarioBlockNote, SystemPromptStatus } from '../../../types';
import { useRouter } from 'next/navigation';
import { NEW_SUPPORTING_DOCS_POLICY } from '../../markdown/newSupportingDocsPolicy';
import { FileJson, AlertCircle, Trash } from 'lucide-react';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { cn } from '@/lib/utils';
import { useUploadScenarioFiles } from '../../../page.state';
import { useCreateBlockNote } from '@blocknote/react';
import { BodySmall } from '@/components/typography/brand';
import { ImportItemKind } from '../../../types';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { getAgent, updateAgent } from '../../../actions';
import { deriveFetchChannel } from '@/app/(dashboard)/agents/utils/deriveChannel';
import { processPendingImports } from '../../../utils/policyImports';
import { useAuthInfo } from '@propelauth/react';
import useGetFullName from '@/hooks/auth/useGetFullName';
import { useDetachSharedPolicy as useDetachSharedPolicyMutation } from '@/app/(dashboard)/shared_policies/page.state';
import type { SharedPolicyTemplate } from '@/app/(dashboard)/shared_policies/types';
import { listSharedPolicyTemplates as listSharedPolicyTemplatesAction } from '@/app/(dashboard)/shared_policies/actions';
import { useActiveTeamHeader } from '@/hooks/useTeams';
import { useQuery } from '@tanstack/react-query';
import { AttachSharedScenarioDialog } from './policies/components/AttachSharedScenarioDialog';
import { getAttachableTemplates } from '@/app/(dashboard)/shared_policies/utils';

interface AgentDetailSidebarProps {
  hasUnsavedChanges?: boolean;
}

const AgentDetailSidebar = ({ hasUnsavedChanges = false }: AgentDetailSidebarProps) => {
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const isDevMode = useAtomValue(isDevModeAtom);
  const [activeFile, setActiveFile] = useAtom(activeFileAtom);
  const [fileList, setFileList] = useState(agentDefaultFileList);
  const [showAddScenarioDialog, setShowAddScenarioDialog] = useState(false);
  const [showAttachSharedScenarioDialog, setShowAttachSharedScenarioDialog] = useState(false);
  const [showAddSupportingDocsDocumentDialog, setShowAddSupportingDocsDocumentDialog] =
    useState(false);
  const [newScenarioName, setNewScenarioName] = useState('');
  const [newSupportingDocsDocName, setNewSupportingDocsDocName] = useState('');
  const [showDeleteScenarioDialog, setShowDeleteScenarioDialog] = useState(false);
  const [showDeleteSupportingDocsDocumentDialog, setShowDeleteSupportingDocsDocumentDialog] =
    useState(false);
  const [scenarioToDelete, setScenarioToDelete] = useState<string | null>(null);
  const [supportingDocsDocumentToDelete, setSupportingDocsDocumentToDelete] = useState<
    string | null
  >(null);
  const [showEditScenarioDialog, setShowEditScenarioDialog] = useState(false);
  const [scenarioToEdit, setScenarioToEdit] = useState<string | null>(null);
  const [editedScenarioName, setEditedScenarioName] = useState('');
  const [showEditSupportingDocsDocumentDialog, setShowEditSupportingDocsDocumentDialog] =
    useState(false);
  const [supportingDocsDocumentToEdit, setSupportingDocsDocumentToEdit] = useState<string | null>(
    null,
  );
  const [editedSupportingDocsDocumentName, setEditedSupportingDocsDocumentName] = useState('');
  const [showUnsavedChangesDialog, setShowUnsavedChangesDialog] = useState(false);
  const [internalHasUnsavedChanges, setInternalHasUnsavedChanges] = useState(hasUnsavedChanges);
  const router = useRouter();
  const sidebarBackState = useAtomValue(sidebarBackStateStorageAtom);
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [dragActive, setDragActive] = useState(false);
  const uploadScenarioFiles = useUploadScenarioFiles();
  const [isUploading, setIsUploading] = useState(false);
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const channel = useAtomValue(selectedChannelAtom);
  const { userClass } = useAuthInfo();
  const fullName = useGetFullName();
  const activeTeamId = useActiveTeamHeader();
  const detachSharedPolicy = useDetachSharedPolicyMutation();

  // Merge local + shared scenarios for UI display only
  const displayScenarios = useMemo(() => {
    const local = selectedAgent?.policies?.scenarios || [];
    const shared = (selectedAgent?.shared_policy_attachments || []).map((att) => ({
      name: att.template_name || att.resolved_version.name,
      blocks: att.resolved_version.blocks || [],
      has_diff_changes: false,
      is_shared: true,
      template_id: att.template_id,
      version_id: att.resolved_version.id,
    }));
    return [...local, ...shared];
  }, [selectedAgent?.policies?.scenarios, selectedAgent?.shared_policy_attachments]);

  // Normalized name sets to prevent collisions between local and shared
  const localScenarioNameSet = useMemo(() => {
    const set = new Set<string>();
    (selectedAgent?.policies?.scenarios || []).forEach((s: any) => {
      const n = (s?.name || '').trim().toLowerCase();
      if (n) set.add(n);
    });
    return set;
  }, [selectedAgent?.policies?.scenarios]);

  const attachedSharedNameSet = useMemo(() => {
    const set = new Set<string>();
    (selectedAgent?.shared_policy_attachments || []).forEach((att: any) => {
      const n = (att?.template_name || att?.resolved_version?.name || '').trim().toLowerCase();
      if (n) set.add(n);
    });
    return set;
  }, [selectedAgent?.shared_policy_attachments]);

  // Get list of attached template IDs to filter from attach dialog
  const attachedTemplateIds = useMemo(() => {
    return new Set((selectedAgent?.shared_policy_attachments || []).map((a) => a.template_id));
  }, [selectedAgent?.shared_policy_attachments]);
  const { data: sharedTemplates } = useQuery<SharedPolicyTemplate[]>({
    queryKey: ['shared_policy_templates_agent', accessToken, activeTeamId],
    enabled: Boolean(accessToken),
    queryFn: async () => {
      if (!accessToken) return [];
      try {
        // Pass activeTeamId to filter to this team's templates only
        return await listSharedPolicyTemplatesAction(accessToken, activeTeamId);
      } catch {
        return [];
      }
    },
  });

  // Memoized attachable templates list to reduce re-renders
  const attachableTemplates = useMemo<SharedPolicyTemplate[]>(() => {
    return getAttachableTemplates(
      (sharedTemplates || []) as SharedPolicyTemplate[],
      activeTeamId,
      attachedTemplateIds,
      localScenarioNameSet,
    );
  }, [sharedTemplates, activeTeamId, attachedTemplateIds, localScenarioNameSet]);

  // Create a new editor instance for markdown conversion
  const editor = useCreateBlockNote();

  // Listen for unsaved changes events from the main component
  useEffect(() => {
    const handleUnsavedChangesEvent = (e: CustomEvent) => {
      setInternalHasUnsavedChanges(e.detail.hasUnsavedChanges);
    };

    window.addEventListener('hasUnsavedChangesEvent', handleUnsavedChangesEvent as EventListener);
    return () => {
      window.removeEventListener(
        'hasUnsavedChangesEvent',
        handleUnsavedChangesEvent as EventListener,
      );
    };
  }, []);

  // Update internal state when prop changes
  useEffect(() => {
    setInternalHasUnsavedChanges(hasUnsavedChanges);
  }, [hasUnsavedChanges]);

  // Update file list when scenarios change in the agent
  useEffect(() => {
    // Create a deep copy of the default file list
    const updatedFileList = JSON.parse(JSON.stringify(agentDefaultFileList));

    // Find the policies folder
    const policiesFolder = updatedFileList.find((folder: any) => folder.name === 'policies');
    if (!policiesFolder) return; // Exit if no policies folder found

    if (
      selectedAgent &&
      selectedAgent.policies &&
      selectedAgent.policies.scenarios &&
      SystemPromptStatus.PENDING_MARKDOWN_DIFFS === selectedAgent.policies.system_prompt_status
    ) {
      // Check if any policy has diff changes
      const anyPolicyHasDiffChanges =
        selectedAgent.policies.rules?.has_diff_changes ||
        selectedAgent.policies.brand?.has_diff_changes ||
        (isDevMode && selectedAgent.policies.overrides?.has_diff_changes) ||
        selectedAgent.policies.scenarios.some((scenario) => scenario.has_diff_changes) ||
        selectedAgent.policies.supporting_docs.some((document) => document.has_diff_changes);

      // Set the diff changes flag on the policies folder
      policiesFolder.has_diff_changes = anyPolicyHasDiffChanges;

      // Update policy files with diff changes status
      if (policiesFolder.files) {
        policiesFolder.files = policiesFolder.files.map((file: any) => {
          if (file.name === 'rules') {
            return {
              ...file,
              has_diff_changes:
                selectedAgent.policies?.system_prompt_status ===
                SystemPromptStatus.PENDING_MARKDOWN_DIFFS,
            };
          } else {
            return {
              ...file,
              has_diff_changes: false,
            };
          }
        });
      }

      const scenariosFolder = policiesFolder.folders?.find(
        (subfolder: any) => subfolder.name === 'scenarios',
      );

      if (scenariosFolder) {
        // Sort scenarios to ensure "example" is at the end
        const sortedScenarios = [...displayScenarios].sort((a, b) => {
          return (a.name || '').localeCompare(b.name || '');
        });

        // Check if any scenario has diff changes
        const anyScenariosHaveDiffChanges = sortedScenarios.some(
          (scenario) => scenario.has_diff_changes,
        );

        // Set the diff changes flag on the scenarios folder
        scenariosFolder.has_diff_changes = anyScenariosHaveDiffChanges;

        // Clear existing scenario files and add the current ones
        scenariosFolder.files = sortedScenarios.map((scenario) => ({
          name: scenario.name,
          type: 'markdown',
          // Allow detaching shared scenarios even if named "example"; protect local "example"
          canDelete: scenario.is_shared ? true : scenario.name !== 'example',
          is_shared: scenario.is_shared || false,
          template_id: scenario.template_id,
          version_id: scenario.version_id,
          has_diff_changes: scenario.has_diff_changes || false,
        }));

        // Mark the scenarios folder as one where files can be added
        scenariosFolder.canAddFiles = true;
      }

      const supportingDocsFolder = policiesFolder.folders?.find(
        (subfolder: any) => subfolder.name === 'supporting_docs',
      );

      if (supportingDocsFolder) {
        // Sort documents to ensure "example" is at the end
        const sortedSupportingDocsDocuments = [...selectedAgent.policies.supporting_docs].sort(
          (a, b) => {
            return a.name.localeCompare(b.name);
          },
        );

        // Check if any document has diff changes
        const anySupportingDocsDocumentsHaveDiffChanges = sortedSupportingDocsDocuments.some(
          (document: any) => document.has_diff_changes,
        );

        // Set the diff changes flag on the supporting docs folder
        supportingDocsFolder.has_diff_changes = anySupportingDocsDocumentsHaveDiffChanges;

        // Clear existing document files and add the current ones
        supportingDocsFolder.files = sortedSupportingDocsDocuments.map((document: any) => ({
          name: document.name,
          type: 'markdown',
          canDelete: document.name !== 'example', // Allow deletion of all documents except example
          has_diff_changes: document.has_diff_changes || false, // Add diff changes flag
        }));

        // Mark the documents folder as one where files can be added
        supportingDocsFolder.canAddFiles = true;
      }
    } else {
      // ELSE BRANCH: Set all has_diff_changes to false

      // Set the main policies folder diff flag to false
      policiesFolder.has_diff_changes = false;

      // Update all policy files to have diff changes set to false
      if (policiesFolder.files) {
        policiesFolder.files = policiesFolder.files.map((file: any) => ({
          ...file,
          has_diff_changes: false,
        }));
      }

      // Find the scenarios folder
      const scenariosFolder = policiesFolder.folders?.find(
        (subfolder: any) => subfolder.name === 'scenarios',
      );

      if (scenariosFolder) {
        // Sort scenarios to ensure "example" is at the end
        const sortedScenarios = [...displayScenarios].sort((a, b) => {
          return (a.name || '').localeCompare(b.name || '');
        });

        // Set the diff changes flag on the scenarios folder to false
        scenariosFolder.has_diff_changes = false;

        // Clear existing scenario files and add the current ones with diff changes set to false
        scenariosFolder.files = sortedScenarios.map((scenario) => ({
          name: scenario.name,
          type: 'markdown',
          // Allow detaching shared scenarios even if named "example"; protect local "example"
          canDelete: scenario.is_shared ? true : scenario.name !== 'example',
          is_shared: scenario.is_shared || false,
          template_id: scenario.template_id,
          version_id: scenario.version_id,
          has_diff_changes: false,
        }));

        // Mark the scenarios folder as one where files can be added
        scenariosFolder.canAddFiles = true;
      }

      // Find the supporting docs folder
      const supportingDocsFolder = policiesFolder.folders?.find(
        (subfolder: any) => subfolder.name === 'supporting_docs',
      );

      if (supportingDocsFolder && selectedAgent?.policies?.supporting_docs) {
        // Sort documents to ensure "example" is at the end
        const sortedSupportingDocsDocuments = [...selectedAgent.policies.supporting_docs].sort(
          (a, b) => {
            return a.name.localeCompare(b.name);
          },
        );

        // Set the diff changes flag on the supporting docs folder to false
        supportingDocsFolder.has_diff_changes = false;

        // Clear existing document files and add the current ones with diff changes set to false
        supportingDocsFolder.files = sortedSupportingDocsDocuments.map((document: any) => ({
          name: document.name,
          type: 'markdown',
          canDelete: true, // Allow deletion of all documents except example
          has_diff_changes: false, // Set diff changes flag to false
        }));

        // Mark the documents folder as one where files can be added
        supportingDocsFolder.canAddFiles = true;
      }

      // Update all other folders within policies
      if (policiesFolder.folders) {
        policiesFolder.folders = policiesFolder.folders.map((subfolder: any) => {
          // Set the folder diff flag to false
          subfolder.has_diff_changes = false;

          // Update all files within the subfolder
          if (subfolder.files) {
            subfolder.files = subfolder.files.map((file: any) => ({
              ...file,
              has_diff_changes: false,
            }));
          }

          return subfolder;
        });
      }
    }

    // Update the file list state regardless of which branch executed
    setFileList(updatedFileList);
  }, [
    selectedAgent?.policies?.scenarios,
    selectedAgent?.policies?.supporting_docs,
    selectedAgent?.policies?.system_prompt_status,
  ]);

  useEffect(() => {
    async function handlePendingImports() {
      if (!selectedAgent) return;

      // Only process if there are any queued imports
      if (selectedAgent.policies?.new_imports && selectedAgent.policies.new_imports.length > 0) {
        try {
          const processed = await processPendingImports(selectedAgent, editor, userClass ?? null);
          if (processed) {
            // Trigger re-render with the updated policies object
            setSelectedAgent({ ...selectedAgent });

            // Persist the changes to the backend if this is a draft
            if (selectedAgent.is_draft && accessToken && fullName) {
              try {
                // First save with isAutoSave=true to persist data without triggering rebuild
                const saved = await updateAgent(accessToken, fullName, selectedAgent, true);
                setSelectedAgent(saved);
                // Then trigger policy rebuild with isAutoSave=false
                const updated = await updateAgent(accessToken, fullName, saved, false);
                setSelectedAgent(updated);
              } catch (err) {
                console.error('Failed to persist pending import processing', err);
                toast.error('Failed to save imported content. Please try again.');
              }
            }
          }
        } catch (err) {
          console.error('Error processing pending policy imports', err);
          toast.error('Failed to process imported content. Please try again.');
        }
      }
    }

    handlePendingImports();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedAgent?.id]);

  const handleFileSelect = (folder: string, file: { name: string; type: string }) => {
    // Special handling for scenario files
    if (folder === 'policies/scenarios') {
      // Make sure the scenario exists in the agent
      const typedScenarios = selectedAgent?.policies?.scenarios || [];
      const scenarioExists = typedScenarios.some((s) => s.name === file.name);

      if (scenarioExists) {
        // Update the atom with the selected file and folder
        setActiveFile({ folder, file: file.name, section: '' });
      }
    } else if (folder === 'policies/supporting_docs') {
      // Make sure the supporting docs document exists in the agent
      const typedSupportingDocs = selectedAgent?.policies?.supporting_docs || [];
      const supportingDocsExists = typedSupportingDocs.some((s) => s.name === file.name);

      if (supportingDocsExists) {
        // Update the atom with the selected file and folder
        setActiveFile({ folder, file: file.name, section: '' });
      }
    } else {
      // Normal file selection for non-scenario files
      setActiveFile({ folder, file: file.name, section: '' });
    }

    // Emit custom event
    window.dispatchEvent(
      new CustomEvent('fileSelected', {
        detail: { folder, fileName: file.name, fileType: file.type },
      }),
    );
  };

  const handleAddFile = (folderPath: string) => {
    // Only handle adding scenarios for now
    if (folderPath === 'policies/scenarios') {
      // Reset dialog state so fields never carry over
      setNewScenarioName('');
      setSelectedFiles([]);
      setError(null);
      setShowAddScenarioDialog(true);
    } else if (folderPath === 'policies/supporting_docs') {
      setShowAddSupportingDocsDocumentDialog(true);
    }
  };

  const handleFilesSelected = (files: File[]) => {
    // Only allow one file
    if (files.length > 1) {
      setError('Please select only one file');
      return;
    }

    // Validate file size (10MB limit)
    const totalSize = files.reduce((acc, file) => acc + file.size, 0);
    if (totalSize > 10 * 1024 * 1024) {
      setError('File size must be less than 10MB');
      return;
    }

    // Validate file type (markdown only)
    const validExtensions = ['.md', '.markdown'];
    const fileExtension = files[0].name.substring(files[0].name.lastIndexOf('.')).toLowerCase();
    if (!validExtensions.includes(fileExtension)) {
      setError('Only markdown files (.md, .markdown) are allowed');
      return;
    }

    setError(null);
    setSelectedFiles(files);
  };

  const handleClearFiles = () => {
    setSelectedFiles([]);
    setError(null);
  };

  const handleDrag = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(e.type === 'dragenter' || e.type === 'dragover');
  };

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);

    const files = Array.from(e.dataTransfer.files);
    handleFilesSelected(files);
  };

  const handleFileChange = (event: React.ChangeEvent<HTMLInputElement>) => {
    const files = event.target.files ? Array.from(event.target.files) : [];
    handleFilesSelected(files);
  };

  const handleAddScenario = useCallback(async () => {
    const trimmedName = newScenarioName.trim();

    // Check for empty name
    if (!trimmedName) {
      toast.error('Scenario name cannot be empty');
      return;
    }

    // Check for minimum length
    if (trimmedName.length < 4) {
      toast.error('Scenario name must be at least 4 characters');
      return;
    }

    // Check for duplicate names against local scenarios
    const existingScenarios = selectedAgent?.policies?.scenarios || [];
    const norm = trimmedName.toLowerCase();
    if (existingScenarios.some((s) => (s.name || '').toLowerCase() === norm)) {
      toast.error('A scenario with this name already exists');
      return;
    }
    // Check for collision with attached shared templates by name
    if (attachedSharedNameSet.has(norm)) {
      toast.error('Name conflicts with an attached shared scenario');
      return;
    }

    try {
      setIsUploading(true);

      if (selectedFiles.length > 0) {
        // If the user selected a file, upload it as before
        await uploadScenarioFiles.mutateAsync({
          files: selectedFiles,
          agentId: selectedAgent?.id || '',
          name: trimmedName,
          kind: ImportItemKind.SCENARIO,
        });

        if (accessToken && selectedAgent) {
          const updatedAgent = await getAgent(
            accessToken,
            selectedAgent.id,
            isDevMode,
            deriveFetchChannel(selectedAgent, channel),
          );

          if (updatedAgent) {
            await processPendingImports(updatedAgent, editor, userClass ?? null);
            setSelectedAgent(updatedAgent);
          }
        }
      } else {
        // No file uploaded – create an empty scenario locally (and persist if possible)
        const newScenario: ScenarioBlockNote = {
          name: trimmedName,
          blocks: [],
          has_diff_changes: false,
        };

        setSelectedAgent((prev) => {
          if (!prev?.policies) return prev;

          // Merge the new scenario into the existing list, keeping it sorted
          const updatedScenarios = [...prev.policies.scenarios, newScenario].sort((a, b) =>
            a.name.localeCompare(b.name),
          );

          return {
            ...prev,
            policies: {
              ...prev.policies,
              scenarios: updatedScenarios,
            },
          };
        });

        // Persist the change if we have the necessary context
        if (accessToken && selectedAgent?.policies && fullName) {
          try {
            await updateAgent(
              accessToken,
              fullName,
              {
                ...selectedAgent,
                policies: {
                  ...selectedAgent.policies,
                  scenarios: [...selectedAgent.policies.scenarios, newScenario].sort((a, b) =>
                    a.name.localeCompare(b.name),
                  ),
                },
              },
              true,
            );
          } catch (err) {
            console.error('Failed to persist new scenario', err);
            // Do not block UI feedback – just inform the user
            toast.error('Failed to save new scenario. Please try again later.');
          }
        }
      }

      // Reset form and close dialog
      setNewScenarioName('');
      setSelectedFiles([]);
      setShowAddScenarioDialog(false);

      // Navigate to the new scenario
      setActiveFile({ folder: 'policies/scenarios', file: trimmedName, section: '' });
      router.push(
        APP_ROUTES.AGENTS.DETAIL.TAB('policies/scenarios_' + trimmedName, selectedAgent!.id),
      );

      toast.success(`Scenario "${trimmedName}" added`);
    } catch (error) {
      console.error('Error creating scenario:', error);
      toast.error('Failed to create scenario. Please try again.');
    } finally {
      setIsUploading(false);
    }
  }, [
    newScenarioName,
    selectedFiles,
    uploadScenarioFiles,
    selectedAgent,
    accessToken,
    fullName,
    isDevMode,
    channel,
    editor,
    userClass,
    setSelectedAgent,
    setActiveFile,
    attachedSharedNameSet,
  ]);

  const handleAddSupportingDocsDoc = async () => {
    const trimmedName = newSupportingDocsDocName.trim();

    // Check for empty name
    if (!trimmedName) {
      toast.error('Supporting docs document name cannot be empty');
      return;
    }

    // Check for minimum length
    if (trimmedName.length < 4) {
      toast.error('Supporting docs document name must be at least 4 characters');
      return;
    }

    // Check for duplicate names
    const existingSupportingDocs = [
      ...(selectedAgent?.policies?.supporting_docs || []),
      ...(selectedAgent?.policies?.scenarios || []),
    ];
    if (existingSupportingDocs.some((s) => s.name.toLowerCase() === trimmedName.toLowerCase())) {
      toast.error('A supporting docs document with this name already exists');
      return;
    }

    try {
      setIsUploading(true);

      if (selectedFiles.length > 0) {
        // Upload the provided markdown file
        await uploadScenarioFiles.mutateAsync({
          files: selectedFiles,
          agentId: selectedAgent?.id || '',
          name: trimmedName,
          kind: ImportItemKind.SUPPORTING_DOCS,
        });

        if (accessToken && selectedAgent) {
          const updatedAgent = await getAgent(
            accessToken,
            selectedAgent.id,
            isDevMode,
            deriveFetchChannel(selectedAgent, channel),
          );

          if (updatedAgent) {
            await processPendingImports(updatedAgent, editor, userClass ?? null);
            setSelectedAgent(updatedAgent);
          }
        }
      } else {
        // Create an empty supporting docs document locally and optionally persist
        const newDocument: BlockNote = {
          name: trimmedName,
          blocks: [],
          has_diff_changes: false,
        };

        setSelectedAgent((prev) => {
          if (!prev?.policies) return prev;

          const updatedDocuments = [...prev.policies.supporting_docs, newDocument].sort((a, b) =>
            a.name.localeCompare(b.name),
          );

          return {
            ...prev,
            policies: {
              ...prev.policies,
              supporting_docs: updatedDocuments,
            },
          };
        });

        if (accessToken && selectedAgent?.policies && fullName) {
          try {
            await updateAgent(
              accessToken,
              fullName,
              {
                ...selectedAgent,
                policies: {
                  ...selectedAgent.policies,
                  supporting_docs: [...selectedAgent.policies.supporting_docs, newDocument].sort(
                    (a, b) => a.name.localeCompare(b.name),
                  ),
                },
              },
              true,
            );
          } catch (err) {
            console.error('Failed to persist new document', err);
            toast.error('Failed to save document. Please try again later.');
          }
        }
      }

      // Reset form and close dialog
      setNewSupportingDocsDocName('');
      setSelectedFiles([]);
      setShowAddSupportingDocsDocumentDialog(false);

      // Navigate to the new document
      setActiveFile({ folder: 'policies/supporting_docs', file: trimmedName, section: '' });
      router.push(
        APP_ROUTES.AGENTS.DETAIL.TAB('policies/supporting_docs_' + trimmedName, selectedAgent!.id),
      );

      toast.success(`Document "${trimmedName}" added`);
    } catch (error) {
      console.error('Error creating document:', error);
      toast.error('Failed to create document. Please try again.');
    } finally {
      setIsUploading(false);
    }
  };

  const handleDeleteFile = async (folderPath: string, fileName: string) => {
    // Handle deleting/detaching scenarios
    if (folderPath === 'policies/scenarios') {
      // Check if it's a shared scenario
      const scenario = displayScenarios.find((s: any) => s.name === fileName);
      if (scenario?.is_shared && scenario?.template_id && selectedAgent) {
        // Detach shared scenario
        try {
          await detachSharedPolicy.mutateAsync({
            agent_id: selectedAgent.id,
            template_id: scenario.template_id,
          });
          // Refetch agent to update UI
          if (accessToken && selectedAgent) {
            const updatedAgent = await getAgent(
              accessToken,
              selectedAgent.id,
              isDevMode,
              deriveFetchChannel(selectedAgent, channel),
            );
            setSelectedAgent(updatedAgent);

            // Navigate away if the detached scenario was active
            if (activeFile.folder === 'policies/scenarios' && activeFile.file === fileName) {
              const remainingScenarios = displayScenarios.filter((s: any) => s.name !== fileName);
              if (remainingScenarios.length > 0 && remainingScenarios[0]?.name) {
                setActiveFile({
                  folder: 'policies/scenarios',
                  file: remainingScenarios[0].name,
                  section: '',
                });
              } else {
                setActiveFile({
                  folder: 'policies',
                  file: 'rules_policy',
                  section: '',
                });
              }
            }
          }
        } catch (e: any) {
          console.error('Failed to detach shared scenario or refresh agent:', e);
          // Error toast for detach is handled by the mutation's onError; add a fallback here
          try {
            if (e?.message) {
              toast.error(e.message);
            }
          } catch {}
        }
      } else {
        // Delete local scenario
        setScenarioToDelete(fileName);
        setShowDeleteScenarioDialog(true);
      }
    } else if (folderPath === 'policies/supporting_docs') {
      setSupportingDocsDocumentToDelete(fileName);
      setShowDeleteSupportingDocsDocumentDialog(true);
    }
  };

  const confirmDeleteScenario = () => {
    if (!scenarioToDelete || !selectedAgent?.policies?.scenarios) return;

    // Remove the scenario
    const typedScenarios = selectedAgent?.policies?.scenarios;
    const updatedScenarios = typedScenarios.filter((s) => s.name !== scenarioToDelete);

    // Update the agent
    setSelectedAgent((prev: any) => {
      if (!prev) return prev;
      return {
        ...prev,
        policies: {
          ...prev.policies,
          scenarios: updatedScenarios,
        },
      };
    });

    // Navigate to another scenario if the deleted one was active
    if (activeFile.folder === 'policies/scenarios' && activeFile.file === scenarioToDelete) {
      if (updatedScenarios.length > 0) {
        setActiveFile({
          folder: 'policies/scenarios',
          file: updatedScenarios[0].name,
          section: '',
        });
      } else {
        setActiveFile({ folder: 'policies', file: 'rules_policy', section: '' });
      }
    }

    // Reset state and close dialog
    setScenarioToDelete(null);
    setShowDeleteScenarioDialog(false);

    toast.success(`Scenario "${scenarioToDelete}" deleted`);
  };

  const confirmDeleteSupportingDocsDocument = () => {
    if (!supportingDocsDocumentToDelete || !selectedAgent?.policies?.supporting_docs) return;

    // Remove the document
    const typedSupportingDocsDocuments = selectedAgent?.policies?.supporting_docs;
    const updatedSupportingDocsDocuments = typedSupportingDocsDocuments.filter(
      (s) => s.name !== supportingDocsDocumentToDelete,
    );

    // Update the agent
    setSelectedAgent((prev: any) => {
      if (!prev) return prev;
      return {
        ...prev,
        policies: {
          ...prev.policies,
          supporting_docs: updatedSupportingDocsDocuments,
        },
      };
    });

    // Navigate to another document if the deleted one was active
    if (
      activeFile.folder === 'policies/supporting_docs' &&
      activeFile.file === supportingDocsDocumentToDelete
    ) {
      if (updatedSupportingDocsDocuments.length > 0) {
        setActiveFile({
          folder: 'policies/supporting_docs',
          file: updatedSupportingDocsDocuments[0].name,
          section: '',
        });
      } else {
        setActiveFile({ folder: 'policies', file: 'rules_policy', section: '' });
      }
    }

    // Reset state and close dialog
    setSupportingDocsDocumentToDelete(null);
    setShowDeleteSupportingDocsDocumentDialog(false);

    toast.success(`Document "${supportingDocsDocumentToDelete}" deleted`);
  };

  const handleEditFile = (folderPath: string, fileName: string) => {
    if (folderPath === 'policies/scenarios') {
      setScenarioToEdit(fileName);
      setEditedScenarioName(fileName);
      setShowEditScenarioDialog(true);
    } else if (folderPath === 'policies/supporting_docs') {
      setSupportingDocsDocumentToEdit(fileName);
      setEditedSupportingDocsDocumentName(fileName);
      setShowEditSupportingDocsDocumentDialog(true);
    }
  };

  const handleSaveEditedScenario = () => {
    const trimmedName = editedScenarioName.trim();

    if (!scenarioToEdit || !trimmedName || !selectedAgent?.policies?.scenarios) {
      return;
    }

    // Check for minimum length
    if (trimmedName.length < 4) {
      toast.error('Scenario name must be at least 4 characters');
      return;
    }

    // Check for duplicate names
    const existingScenarios = selectedAgent.policies.scenarios || [];
    const norm = trimmedName.toLowerCase();
    if (
      trimmedName !== scenarioToEdit &&
      existingScenarios.some((s) => (s.name || '').toLowerCase() === norm)
    ) {
      toast.error('A scenario with this name already exists');
      return;
    }
    // Prevent renaming a local scenario to collide with an attached shared scenario
    if (attachedSharedNameSet.has(norm)) {
      toast.error('Name conflicts with an attached shared scenario');
      return;
    }

    // Update the scenario name
    const updatedScenarios = selectedAgent.policies.scenarios.map((s) => {
      if (s.name === scenarioToEdit) {
        return { ...s, name: trimmedName };
      }
      return s;
    });

    // Sort scenarios to ensure "example" is at the end
    updatedScenarios.sort((a, b) => {
      return a.name.localeCompare(b.name);
    });

    // Update the agent
    setSelectedAgent((prev: any) => {
      if (!prev) return prev;
      return {
        ...prev,
        policies: {
          ...prev.policies,
          scenarios: updatedScenarios,
        },
      };
    });

    // Update active file if it was the edited scenario
    if (activeFile.folder === 'policies/scenarios' && activeFile.file === scenarioToEdit) {
      setActiveFile({ folder: 'policies/scenarios', file: trimmedName, section: '' });
    }

    // Reset state and close dialog
    setScenarioToEdit(null);
    setEditedScenarioName('');
    setShowEditScenarioDialog(false);

    toast.success(`Scenario renamed to "${trimmedName}"`);
  };

  const handleSaveEditedSupportingDocsDocument = () => {
    const trimmedName = editedSupportingDocsDocumentName.trim();

    if (
      !supportingDocsDocumentToEdit ||
      !trimmedName ||
      !selectedAgent?.policies?.supporting_docs
    ) {
      return;
    }

    // Check for minimum length
    if (trimmedName.length < 4) {
      toast.error('Supporting docs document name must be at least 4 characters');
      return;
    }

    // Check for duplicate names
    const existingSupportingDocsDocuments = selectedAgent.policies.supporting_docs || [];
    if (
      trimmedName !== supportingDocsDocumentToEdit &&
      existingSupportingDocsDocuments.some(
        (s) => s.name.toLowerCase() === trimmedName.toLowerCase(),
      )
    ) {
      toast.error('A document with this name already exists');
      return;
    }

    // Update the document name
    const updatedSupportingDocsDocuments = selectedAgent.policies.supporting_docs.map((s) => {
      if (s.name === supportingDocsDocumentToEdit) {
        return { ...s, name: trimmedName };
      }
      return s;
    });

    // Sort documents to ensure "example" is at the end
    updatedSupportingDocsDocuments.sort((a, b) => {
      return a.name.localeCompare(b.name);
    });

    // Update the agent
    setSelectedAgent((prev: any) => {
      if (!prev) return prev;
      return {
        ...prev,
        policies: {
          ...prev.policies,
          supporting_docs: updatedSupportingDocsDocuments,
        },
      };
    });

    // Update active file if it was the edited document
    if (
      activeFile.folder === 'policies/supporting_docs' &&
      activeFile.file === supportingDocsDocumentToEdit
    ) {
      setActiveFile({
        folder: 'policies/supporting_docs',
        file: trimmedName,
        section: '',
      });
    }

    // Reset state and close dialog
    setSupportingDocsDocumentToEdit(null);
    setEditedSupportingDocsDocumentName('');
    setShowEditSupportingDocsDocumentDialog(false);

    toast.success(`Supporting docs document renamed to "${trimmedName}"`);
  };

  useEffect(() => {
    // Set initial active file based on the first folder and file in the list
    if (agentDefaultFileList?.length > 0 && agentDefaultFileList[0]?.files?.length > 0) {
      setActiveFile({
        folder: agentDefaultFileList[0].name,
        file: agentDefaultFileList[0]?.files[0]?.name,
        section: '',
      });
    }
  }, [setActiveFile]);

  // Handle back button click
  const handleBackClick = async () => {
    // Then check for general unsaved changes
    if (internalHasUnsavedChanges || hasUnsavedChanges) {
      setShowUnsavedChangesDialog(true);
      return;
    }

    // No unsaved changes, proceed with navigation
    // If it's not a draft, go back to agents listing
    // When navigating to the agent detail page, the caller can specify the back functionality
    router.push(sidebarBackState);
  };

  // Handle discarding changes and proceeding with navigation
  const handleDiscardChanges = () => {
    setShowUnsavedChangesDialog(false);

    // For draft agents, navigate to the live version
    router.push(APP_ROUTES.AGENTS.ROOT);
  };

  if (!selectedAgent) {
    return (
      <FileListSidebar
        fileList={fileList}
        header="Agent Files"
        backButton={{
          href: APP_ROUTES.AGENTS.ROOT,
          label: 'Back to agents',
          onClick: handleBackClick,
        }}
        isDevMode={isDevMode}
        hasUnsavedChanges={internalHasUnsavedChanges || hasUnsavedChanges}
      />
    );
  }

  return (
    <>
      <FileListSidebar
        fileList={fileList}
        header={'Agent configuration'}
        backButton={{
          href: APP_ROUTES.AGENTS.ROOT,
          label: 'Return to dashboard',
          onClick: handleBackClick,
        }}
        onFileSelect={handleFileSelect}
        selectedFile={activeFile}
        isDevMode={isDevMode}
        onAddFile={handleAddFile}
        onDeleteFile={handleDeleteFile}
        onEditFile={handleEditFile}
        hasUnsavedChanges={internalHasUnsavedChanges || hasUnsavedChanges}
      />

      {/* Unsaved Changes Dialog */}
      {selectedAgent.is_draft && (
        <Dialog open={showUnsavedChangesDialog} onOpenChange={setShowUnsavedChangesDialog}>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>Unsaved Changes</DialogTitle>
              <DialogDescription>
                You have unsaved changes. Would you like to save them before leaving?
              </DialogDescription>
            </DialogHeader>
            <div className="flex justify-end space-x-2 pt-4">
              <Button variant="outline" onClick={() => setShowUnsavedChangesDialog(false)}>
                Cancel
              </Button>
              <Button variant="destructive" onClick={handleDiscardChanges}>
                Discard & exit
              </Button>
            </div>
          </DialogContent>
        </Dialog>
      )}

      {/* Add Scenario Dialog */}
      <Dialog
        open={showAddScenarioDialog}
        onOpenChange={(open) => {
          if (!isUploading) {
            setShowAddScenarioDialog(open);
          }
        }}
      >
        <DialogContent className="sm:max-w-[700px]">
          <DialogHeader>
            <DialogTitle>Create New Scenario</DialogTitle>
            <BodySmall isSecondary={true}>
              Create a local scenario or use "Attach Shared Scenario" to add a shared one
            </BodySmall>
          </DialogHeader>
          <div className="flex flex-col space-y-4 py-4">
            <Input
              placeholder="Scenario name (e.g., 'Customer Billing Inquiry')"
              value={newScenarioName}
              onChange={(e) => setNewScenarioName(e.target.value)}
              className="col-span-3"
              disabled={isUploading}
            />

            <div
              className={cn(
                'mt-4 flex flex-col items-center justify-center border-2 border-dashed rounded-lg p-4 transition-colors',
                dragActive ? 'border-primary bg-primary/5' : 'border-muted-foreground/25',
                error && 'border-destructive/50 bg-destructive/5',
                isUploading && 'opacity-50 pointer-events-none',
              )}
              onDragEnter={handleDrag}
              onDragLeave={handleDrag}
              onDragOver={handleDrag}
              onDrop={handleDrop}
            >
              <div className="flex flex-col items-center justify-center text-center">
                <div
                  className={cn(
                    'rounded-full p-4 mb-4',
                    dragActive ? 'bg-primary/10' : 'bg-muted',
                    error && 'bg-destructive/10',
                  )}
                >
                  <FileJson
                    className={cn(
                      'h-8 w-8',
                      dragActive ? 'text-primary' : 'text-muted-foreground',
                      error && 'text-destructive',
                    )}
                  />
                </div>
                <div className="mb-2 text-lg font-medium">
                  {error ? (
                    <span className="text-destructive flex items-center gap-2">
                      <AlertCircle className="h-5 w-5" />
                      {error}
                    </span>
                  ) : isUploading ? (
                    'Uploading...'
                  ) : (
                    '(Optional) Drag a markdown file here'
                  )}
                </div>
                <p className="mb-4 text-sm text-muted-foreground">or click to browse (max 10MB)</p>
                <Input
                  id="scenario-files"
                  type="file"
                  onChange={handleFileChange}
                  className="hidden"
                  disabled={isUploading}
                  accept=".md,.markdown"
                />
                <Button
                  variant="outline"
                  onClick={() => document.getElementById('scenario-files')?.click()}
                  disabled={isUploading}
                >
                  Choose File
                </Button>
              </div>
            </div>

            {selectedFiles.length > 0 && (
              <Alert className="mt-4">
                <AlertDescription className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <FileJson className="h-4 w-4" />
                    {selectedFiles.length} file(s) selected
                    {selectedFiles.map((file) => (
                      <span key={file.name} className="ml-2">
                        • {file.name} ({(file.size / 1024).toFixed(1)}KB)
                      </span>
                    ))}
                  </div>
                  <Button
                    variant="ghost"
                    size="icon"
                    className="h-8 w-8 text-muted-foreground hover:text-destructive"
                    onClick={handleClearFiles}
                    disabled={isUploading}
                  >
                    <Trash className="h-4 w-4" />
                  </Button>
                </AlertDescription>
              </Alert>
            )}

            <div className="flex justify-end space-x-2">
              <Button
                variant="outline"
                onClick={() => {
                  setShowAddScenarioDialog(false);
                  setNewScenarioName('');
                  setSelectedFiles([]);
                  setError(null);
                }}
                disabled={isUploading}
              >
                Cancel
              </Button>
              <Button
                variant="outline"
                onClick={() => {
                  setShowAddScenarioDialog(false);
                  setShowAttachSharedScenarioDialog(true);
                  setNewScenarioName('');
                  setSelectedFiles([]);
                  setError(null);
                }}
                disabled={isUploading || !selectedAgent?.system_prompt_config?.enabled}
              >
                Attach Shared
              </Button>
              <Button onClick={handleAddScenario} disabled={isUploading}>
                {isUploading ? 'Adding...' : 'Create Local'}
              </Button>
            </div>
          </div>
        </DialogContent>
      </Dialog>

      {/* Add Supporting Docs Document Dialog */}
      <Dialog
        open={showAddSupportingDocsDocumentDialog}
        onOpenChange={(open) => {
          if (!isUploading) {
            setShowAddSupportingDocsDocumentDialog(open);
          }
        }}
      >
        <DialogContent className="sm:max-w-[700px]">
          <DialogHeader>
            <DialogTitle>Add document</DialogTitle>
            <BodySmall isSecondary={true}>
              Start with an empty document or upload an existing markdown file.
            </BodySmall>
          </DialogHeader>
          <div className="flex flex-col space-y-4 py-4">
            <Input
              placeholder="Document name"
              value={newSupportingDocsDocName}
              onChange={(e) => setNewSupportingDocsDocName(e.target.value)}
              className="col-span-3"
              disabled={isUploading}
            />

            <div
              className={cn(
                'mt-4 flex flex-col items-center justify-center border-2 border-dashed rounded-lg p-4 transition-colors',
                dragActive ? 'border-primary bg-primary/5' : 'border-muted-foreground/25',
                error && 'border-destructive/50 bg-destructive/5',
                isUploading && 'opacity-50 pointer-events-none',
              )}
              onDragEnter={handleDrag}
              onDragLeave={handleDrag}
              onDragOver={handleDrag}
              onDrop={handleDrop}
            >
              <div className="flex flex-col items-center justify-center text-center">
                <div
                  className={cn(
                    'rounded-full p-4 mb-4',
                    dragActive ? 'bg-primary/10' : 'bg-muted',
                    error && 'bg-destructive/10',
                  )}
                >
                  <FileJson
                    className={cn(
                      'h-8 w-8',
                      dragActive ? 'text-primary' : 'text-muted-foreground',
                      error && 'text-destructive',
                    )}
                  />
                </div>
                <div className="mb-2 text-lg font-medium">
                  {error ? (
                    <span className="text-destructive flex items-center gap-2">
                      <AlertCircle className="h-5 w-5" />
                      {error}
                    </span>
                  ) : isUploading ? (
                    'Uploading...'
                  ) : (
                    '(Optional) Drag a markdown file here'
                  )}
                </div>
                <p className="mb-4 text-sm text-muted-foreground">or click to browse (max 10MB)</p>
                <Input
                  id="general-info-files"
                  type="file"
                  onChange={handleFileChange}
                  className="hidden"
                  disabled={isUploading}
                  accept=".md,.markdown"
                />
                <Button
                  variant="outline"
                  onClick={() => document.getElementById('general-info-files')?.click()}
                  disabled={isUploading}
                >
                  Choose File
                </Button>
              </div>
            </div>

            {selectedFiles.length > 0 && (
              <Alert className="mt-4">
                <AlertDescription className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <FileJson className="h-4 w-4" />
                    {selectedFiles.length} file(s) selected
                    {selectedFiles.map((file) => (
                      <span key={file.name} className="ml-2">
                        • {file.name} ({(file.size / 1024).toFixed(1)}KB)
                      </span>
                    ))}
                  </div>
                  <Button
                    variant="ghost"
                    size="icon"
                    className="h-8 w-8 text-muted-foreground hover:text-destructive"
                    onClick={handleClearFiles}
                    disabled={isUploading}
                  >
                    <Trash className="h-4 w-4" />
                  </Button>
                </AlertDescription>
              </Alert>
            )}

            <div className="flex justify-end space-x-2">
              <Button
                variant="outline"
                onClick={() => {
                  setShowAddSupportingDocsDocumentDialog(false);
                  setNewSupportingDocsDocName('');
                  setSelectedFiles([]);
                  setError(null);
                }}
                disabled={isUploading}
              >
                Cancel
              </Button>
              <Button onClick={handleAddSupportingDocsDoc} disabled={isUploading}>
                {isUploading ? 'Adding...' : 'Add document'}
              </Button>
            </div>
          </div>
        </DialogContent>
      </Dialog>

      {/* Delete Scenario Dialog */}
      <Dialog open={showDeleteScenarioDialog} onOpenChange={setShowDeleteScenarioDialog}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Delete Scenario</DialogTitle>
            <DialogDescription>
              Are you sure you want to delete the scenario "{scenarioToDelete}
              "? This action cannot be undone.
            </DialogDescription>
          </DialogHeader>
          <div className="flex justify-end space-x-2 pt-4">
            <Button
              variant="outline"
              onClick={() => {
                setShowDeleteScenarioDialog(false);
                setScenarioToDelete(null);
              }}
            >
              Cancel
            </Button>
            <Button variant="destructive" onClick={confirmDeleteScenario}>
              Delete
            </Button>
          </div>
        </DialogContent>
      </Dialog>

      {/* Delete Supporting Docs Document Dialog */}
      <Dialog
        open={showDeleteSupportingDocsDocumentDialog}
        onOpenChange={setShowDeleteSupportingDocsDocumentDialog}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Delete document</DialogTitle>
            <DialogDescription>
              Are you sure you want to delete the document "{supportingDocsDocumentToDelete}"? This
              action cannot be undone.
            </DialogDescription>
          </DialogHeader>
          <div className="flex justify-end space-x-2 pt-4">
            <Button
              variant="outline"
              onClick={() => {
                setShowDeleteSupportingDocsDocumentDialog(false);
                setSupportingDocsDocumentToDelete(null);
              }}
            >
              Cancel
            </Button>
            <Button variant="destructive" onClick={confirmDeleteSupportingDocsDocument}>
              Delete
            </Button>
          </div>
        </DialogContent>
      </Dialog>

      {/* Edit Scenario Dialog */}
      {showEditScenarioDialog && (
        <Dialog open={showEditScenarioDialog} onOpenChange={setShowEditScenarioDialog}>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>Edit Scenario Name</DialogTitle>
              <DialogDescription>Enter a new name for the scenario.</DialogDescription>
            </DialogHeader>
            <Input
              value={editedScenarioName}
              onChange={(e) => setEditedScenarioName(e.target.value)}
              placeholder="Scenario name"
              className="mt-4"
              autoFocus
            />
            <div className="flex justify-end space-x-2 pt-4">
              <Button
                variant="outline"
                onClick={() => {
                  setShowEditScenarioDialog(false);
                  setScenarioToEdit(null);
                  setEditedScenarioName('');
                }}
              >
                Cancel
              </Button>
              <Button onClick={handleSaveEditedScenario}>Save</Button>
            </div>
          </DialogContent>
        </Dialog>
      )}

      {/* Edit Supporting Docs Document Dialog */}
      {showEditSupportingDocsDocumentDialog && (
        <Dialog
          open={showEditSupportingDocsDocumentDialog}
          onOpenChange={setShowEditSupportingDocsDocumentDialog}
        >
          <DialogContent>
            <DialogHeader>
              <DialogTitle>Edit document name</DialogTitle>
              <DialogDescription>Enter a new name for the document.</DialogDescription>
            </DialogHeader>
            <Input
              value={editedSupportingDocsDocumentName}
              onChange={(e) => setEditedSupportingDocsDocumentName(e.target.value)}
              placeholder="Document name"
              className="mt-4"
              autoFocus
            />
            <div className="flex justify-end space-x-2 pt-4">
              <Button
                variant="outline"
                onClick={() => {
                  setShowEditSupportingDocsDocumentDialog(false);
                  setSupportingDocsDocumentToEdit(null);
                  setEditedSupportingDocsDocumentName('');
                }}
              >
                Cancel
              </Button>
              <Button onClick={handleSaveEditedSupportingDocsDocument}>Save</Button>
            </div>
          </DialogContent>
        </Dialog>
      )}

      {/* Attach Shared Scenario Dialog */}
      {selectedAgent && (
        <AttachSharedScenarioDialog
          isOpen={showAttachSharedScenarioDialog}
          onOpenChange={setShowAttachSharedScenarioDialog}
          templates={attachableTemplates}
          isLoadingTemplates={false}
          agentId={selectedAgent.id}
          activeTeamId={activeTeamId}
          localScenarioNames={localScenarioNameSet}
          attachedTemplateIds={attachedTemplateIds}
          onSuccess={async () => {
            // Refetch agent to show newly attached scenario
            if (accessToken && selectedAgent) {
              const updatedAgent = await getAgent(
                accessToken,
                selectedAgent.id,
                isDevMode,
                deriveFetchChannel(selectedAgent, channel),
              );
              setSelectedAgent(updatedAgent);
            }
          }}
        />
      )}
    </>
  );
};

export default AgentDetailSidebar;
