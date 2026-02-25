'use client';

import { getTaskStatus, getUploadUrl, notifyUploadComplete } from '../../actions';
import {
  KBDocument,
  KnowledgeBase,
  S3PreSignedUrl,
  DocumentUploadTask,
  KBDocumentsTaskStatus,
} from '../../types';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { activeKnowledgeBaseTaskStatusAtom } from '@/jotai/knowledgeBase';
import { cn } from '@/lib/utils';
import { useAtom, useAtomValue, useSetAtom } from 'jotai';
import { Upload, FileJson, AlertCircle, Trash, ChevronDown, RefreshCw } from 'lucide-react';
import { useState, useCallback, useEffect } from 'react';
import { toast } from 'sonner';
import { useRouter } from 'next/navigation';
import { useQueryClient } from '@tanstack/react-query';
import useIsMemberRole from '@/hooks/auth/useIsMemberRole';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import { SyncUrlsModal } from './sync-urls';

// Types
interface UploadModalProps {
  kb: KnowledgeBase;
}

interface FilePreviewProps {
  preview: any[] | null;
}

interface FileInfoProps {
  file: File | null;
  lineCount: number | null;
  onClear: () => void;
}

interface DropZoneProps {
  error: string | null;
  dragActive: boolean;
  onDrag: (e: React.DragEvent<HTMLDivElement>) => void;
  onDrop: (e: React.DragEvent<HTMLDivElement>) => void;
  onFileSelect: (e: React.ChangeEvent<HTMLInputElement>) => void;
}

// Upload Modal
export const UploadModal = ({ kb }: UploadModalProps) => {
  const router = useRouter();
  const isMember = useIsMemberRole();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const [taskStatus, setTaskStatus] = useAtom(activeKnowledgeBaseTaskStatusAtom);

  const queryClient = useQueryClient();

  // State management
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<any[] | null>(null);
  const [isOpen, setIsOpen] = useState(false);
  const [dragActive, setDragActive] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lineCount, setLineCount] = useState<number | null>(null);
  const [allDocuments, setAllDocuments] = useState<KBDocument[] | null>(null);
  const [isCheckingTask, setIsCheckingTask] = useState(true);
  const [showSyncModal, setShowSyncModal] = useState(false);

  // Helper to reset file-related state
  const resetFileState = useCallback((errorMsg: string | null = null) => {
    setFile(null);
    setPreview(null);
    setError(errorMsg);
    setLineCount(null);
    setAllDocuments(null);
  }, []);

  // Initial fetch of task status when component mounts
  useEffect(() => {
    async function fetchTaskStatus() {
      if (!accessToken) return;

      try {
        setIsCheckingTask(true);
        const task = await getTaskStatus(accessToken, kb.id);

        if (task) {
          // Update the global task status atom
          setTaskStatus(task.status);
        } else {
          // No active task
          setTaskStatus(null as unknown as KBDocumentsTaskStatus);
        }
      } catch (error) {
        console.error('Error fetching task status:', error);
      } finally {
        setIsCheckingTask(false);
      }
    }

    fetchTaskStatus();
  }, [accessToken, kb.id, setTaskStatus]);

  // Reset state when modal opens
  useEffect(() => {
    if (isOpen) {
      resetFileState();
    }
  }, [isOpen, resetFileState]);

  // Poll for task status updates
  useEffect(() => {
    let intervalId: NodeJS.Timeout | null = null;

    // Only poll if we have an active processing task
    if (
      [KBDocumentsTaskStatus.STARTED, KBDocumentsTaskStatus.PROCESSING].includes(taskStatus as any)
    ) {
      intervalId = setInterval(async () => {
        if (!accessToken) return;

        try {
          const task = await getTaskStatus(accessToken, kb.id);

          if (task) {
            // Update the global task status
            setTaskStatus(task.status);

            // Show appropriate toast message on completion
            if (task.status === KBDocumentsTaskStatus.COMPLETED) {
              toast.success('Documents processed successfully!');
              queryClient.invalidateQueries({
                queryKey: ['knowledge.documents', kb.id],
                exact: false,
              });
              router.refresh();
            } else if (task.status === KBDocumentsTaskStatus.FAILED) {
              toast.error('Document processing failed. Please try again.');
            }

            // Stop polling if task is complete or failed
            if (
              [KBDocumentsTaskStatus.COMPLETED, KBDocumentsTaskStatus.FAILED].includes(task.status)
            ) {
              if (intervalId) clearInterval(intervalId);
            }
          } else {
            // No task found, stop polling
            setTaskStatus(null as unknown as KBDocumentsTaskStatus);
            if (intervalId) clearInterval(intervalId);
          }
        } catch (error) {
          console.error('Error fetching task status:', error);
        }
      }, 3000);
    }

    return () => {
      if (intervalId) clearInterval(intervalId);
    };
  }, [accessToken, kb.id, taskStatus, setTaskStatus, router]);

  // Simplified upload function
  async function handleUploadDocuments() {
    // Set status to PROCESSING at the start
    setTaskStatus(KBDocumentsTaskStatus.PROCESSING);

    try {
      // Get upload URL
      const s3PreSignedUrl = await getUploadUrl(accessToken as string, kb.id);

      // Prepare form data
      const formData = new FormData();
      Object.entries(s3PreSignedUrl.fields).forEach(([key, value]) => {
        formData.append(key, value);
      });
      formData.append('file', file as File);

      // Upload to S3
      const response = await fetch(s3PreSignedUrl.url, {
        method: 'POST',
        body: formData,
      });

      if (response.status !== 204) {
        const errorText = await response.text();
        throw new Error(`Upload failed: ${response.status} ${response.statusText}`);
      }

      // Notify backend
      await notifyUploadComplete(accessToken as string, kb.id, s3PreSignedUrl.file_name as string);

      // Close modal and reset state
      setIsOpen(false);
      setFile(null);
      setPreview(null);
      setError(null);

      // Add this line to invalidate queries related to knowledge base documents
      queryClient.invalidateQueries({
        queryKey: ['knowledge.documents', kb.id],
        exact: false,
      });

      toast.success('File upload initiated!');
    } catch (error) {
      console.error('Upload error:', error);
      toast.error('Failed to upload documents. Please try again.');
      setTaskStatus(KBDocumentsTaskStatus.FAILED);
    }
  }

  // Determine if upload should be disabled
  const isProcessing = [KBDocumentsTaskStatus.STARTED, KBDocumentsTaskStatus.PROCESSING].includes(
    taskStatus as any,
  );

  // File processing logic
  const processFile = useCallback(
    (file: File) => {
      // Validation
      if (!file.name.endsWith('.jsonl')) {
        setError('Please upload a JSONL file');
        return;
      }
      if (file.size > 100 * 1024 * 1024) {
        // 100MB limit
        setError('File size must be less than 100MB');
        return;
      }

      // Reset error state and set file
      setError(null);
      setFile(file);

      // Read and parse file
      const reader = new FileReader();
      reader.onload = (e) => {
        try {
          const content = e.target?.result as string;
          const lines = content.split('\n').filter((line) => line.trim() !== '');
          const jsonData = lines.map((line) => JSON.parse(line));

          // Validate required fields in all documents
          const validationErrors: string[] = [];
          jsonData.forEach((doc, index) => {
            const lineNum = index + 1;
            // Validate title: must be a non-empty string
            if (typeof doc.title !== 'string') {
              validationErrors.push(`Line ${lineNum}: 'title' must be a string`);
            } else if (!doc.title.trim()) {
              validationErrors.push(`Line ${lineNum}: 'title' cannot be empty`);
            }
            // Validate source: must be a string if provided (can be empty)
            if (doc.source !== undefined && typeof doc.source !== 'string') {
              validationErrors.push(`Line ${lineNum}: 'source' must be a string`);
            }
            // Validate content: must be a non-empty string
            if (typeof doc.content !== 'string') {
              validationErrors.push(`Line ${lineNum}: 'content' must be a string`);
            } else if (!doc.content.trim()) {
              validationErrors.push(`Line ${lineNum}: 'content' cannot be empty`);
            }
          });

          // If validation errors, show first error + count of remaining
          if (validationErrors.length > 0) {
            let errorMsg = validationErrors[0];
            if (validationErrors.length > 1) {
              const remaining = validationErrors.length - 1;
              errorMsg = `${validationErrors[0]} (and ${remaining} more error${remaining > 1 ? 's' : ''})`;
            }
            resetFileState(errorMsg);
            return;
          }

          setLineCount(lines.length);
          setAllDocuments(jsonData);
          setPreview(jsonData.slice(0, 3));
        } catch (err) {
          resetFileState('Invalid JSONL format');
        }
      };
      reader.readAsText(file);
    },
    [resetFileState],
  );

  // Event handlers
  const handleDrag = useCallback((e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(e.type === 'dragenter' || e.type === 'dragover');
  }, []);

  const handleDrop = useCallback(
    (e: React.DragEvent<HTMLDivElement>) => {
      e.preventDefault();
      e.stopPropagation();
      setDragActive(false);

      const droppedFile = e.dataTransfer.files[0];
      if (droppedFile) {
        processFile(droppedFile);
      }
    },
    [processFile],
  );

  const handleFileChange = useCallback(
    (event: React.ChangeEvent<HTMLInputElement>) => {
      const selectedFile = event.target.files?.[0];
      if (selectedFile) {
        processFile(selectedFile);
      }
    },
    [processFile],
  );

  const handleUpload = useCallback(() => {
    if (file && preview) {
      handleUploadDocuments();
      setIsOpen(false);
      setFile(null);
      setPreview(null);
      setError(null);
    }
  }, [file, preview]);

  const handleClose = useCallback(() => {
    setIsOpen(false);
    resetFileState();
  }, [resetFileState]);

  const clearFile = useCallback(() => {
    resetFileState();
  }, [resetFileState]);

  return (
    <>
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button variant="default" disabled={isProcessing || isMember} size="sm">
            {isCheckingTask ? (
              <>Checking status...</>
            ) : isProcessing ? (
              <>Processing...</>
            ) : (
              <>
                <Upload className="mr-2 h-4 w-4" />
                Import
                <ChevronDown className="ml-2 h-4 w-4" />
              </>
            )}
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent>
          <DropdownMenuItem onClick={() => setIsOpen(true)}>
            <FileJson className="mr-2 h-4 w-4" />
            Upload Documents
          </DropdownMenuItem>
          <DropdownMenuItem onClick={() => setShowSyncModal(true)}>
            <RefreshCw className="mr-2 h-4 w-4" />
            Sync URLs
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>

      <Dialog open={isOpen} onOpenChange={setIsOpen}>
        <DialogContent className="sm:max-w-[700px] overflow-hidden flex flex-col max-h-[90vh]">
          <div className="overflow-y-auto flex-1">
            <DialogHeader>
              <DialogTitle className="text-2xl">Import Documents</DialogTitle>
              <p className="text-muted-foreground mt-2">
                Upload a JSONL file to import document data into your knowledge base.
              </p>
            </DialogHeader>

            <DropZone
              error={error}
              dragActive={dragActive}
              onDrag={handleDrag}
              onDrop={handleDrop}
              onFileSelect={handleFileChange}
            />

            <FilePreview preview={preview} />

            <FileInfo file={file} lineCount={lineCount} onClear={clearFile} />
          </div>

          <DialogFooter className="mt-4 pt-4 border-t">
            <Button variant="outline" onClick={handleClose}>
              Cancel
            </Button>
            <Button onClick={handleUpload} disabled={!file || !!error || isMember}>
              Import
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <SyncUrlsModal kbId={kb.id} isOpen={showSyncModal} onOpenChange={setShowSyncModal} />
    </>
  );
};

// File Preview Section
const FilePreview = ({ preview }: FilePreviewProps) => {
  if (!preview) return null;

  const truncateContent = (content: string) => {
    if (content.length > 200) {
      return content.substring(0, 200) + '...';
    }
    return content;
  };

  const formatPreviewItem = (item: any) => {
    const formatted = { ...item };
    if (formatted.content) {
      formatted.content = truncateContent(formatted.content);
    }
    return formatted;
  };

  return (
    <div className="mt-4">
      <div className="flex items-center justify-between mb-2">
        <h3 className="font-medium">Preview</h3>
        <span className="text-sm text-muted-foreground">Showing first 3 items</span>
      </div>
      <div className="min-h-[80px] max-h-[120px] overflow-auto rounded-md border bg-muted/50">
        {preview.map((item, index) => (
          <div key={index} className="border-b last:border-b-0 p-3">
            <pre className="text-sm whitespace-pre-wrap break-words font-mono">
              {JSON.stringify(formatPreviewItem(item), null, 2)}
            </pre>
          </div>
        ))}
      </div>
    </div>
  );
};

// File Information Alert
const FileInfo = ({ file, lineCount, onClear }: FileInfoProps) => {
  const isMember = useIsMemberRole();
  if (!file) return null;

  return (
    <Alert className="mt-4">
      <AlertDescription className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <FileJson className="h-4 w-4" />
          {file.name} ({(file.size / 1024).toFixed(1)}KB)
          {lineCount && <span className="ml-2">• {lineCount} documents</span>}
        </div>
        <Button
          variant="ghost"
          size="icon"
          className="h-8 w-8 text-muted-foreground hover:text-destructive"
          onClick={onClear}
          disabled={isMember}
        >
          <Trash className="h-4 w-4" />
        </Button>
      </AlertDescription>
    </Alert>
  );
};

// Drop Zone
const DropZone = ({ error, dragActive, onDrag, onDrop, onFileSelect }: DropZoneProps) => {
  return (
    <div
      className={cn(
        'mt-4 flex flex-col items-center justify-center border-2 border-dashed rounded-lg p-4 transition-colors',
        dragActive ? 'border-primary bg-primary/5' : 'border-muted-foreground/25',
        error && 'border-destructive/50 bg-destructive/5',
      )}
      onDragEnter={onDrag}
      onDragLeave={onDrag}
      onDragOver={onDrag}
      onDrop={onDrop}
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
          ) : (
            'Drag JSONL here'
          )}
        </div>
        <p className="mb-2 text-sm text-muted-foreground">or click to browse (max 100MB)</p>
        <p className="mb-4 text-xs text-muted-foreground">
          Required: <code className="bg-muted px-1 rounded">title</code>,{' '}
          <code className="bg-muted px-1 rounded">content</code> | Optional:{' '}
          <code className="bg-muted px-1 rounded">source</code>,{' '}
          <code className="bg-muted px-1 rounded">tags</code>
        </p>
        <Input id="file" type="file" accept=".jsonl" onChange={onFileSelect} className="hidden" />
        <Button variant="outline" onClick={() => document.getElementById('file')?.click()}>
          Choose File
        </Button>
      </div>
    </div>
  );
};
