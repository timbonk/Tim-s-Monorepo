'use client';

import React, { useState, useRef } from 'react';
import { cn } from '@/lib/utils';
import { UploadCloud, AlertCircle, FileText, Trash } from 'lucide-react';

export interface DropZoneProps {
  files: File[];
  onFilesChange: (files: File[]) => void;
  /**
   * Accept attribute for <input type="file" />. Defaults to common doc types.
   */
  accept?: string;
  /**
   * Maximum file size allowed (in megabytes). Defaults to 10 MB.
   */
  maxSizeMB?: number;
}

export const DropZone = ({
  files,
  onFilesChange,
  accept = 'application/pdf,application/msword,application/vnd.openxmlformats-officedocument.wordprocessingml.document,text/plain',
  maxSizeMB = 20,
}: DropZoneProps) => {
  const [dragActive, setDragActive] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const validateFiles = (fileList: FileList) => {
    const arr = Array.from(fileList);
    const tooBig = arr.some((f) => f.size > maxSizeMB * 1024 * 1024);
    if (tooBig) {
      setError(`Each file must be < ${maxSizeMB} MB`);
      return null;
    }
    setError(null);
    return arr;
  };

  const handleFiles = (fileList: FileList) => {
    const valid = validateFiles(fileList);
    if (valid) onFilesChange(valid);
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
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      handleFiles(e.dataTransfer.files);
    }
  };

  return (
    <div className="space-y-2">
      <div
        className={cn(
          'flex flex-col items-center justify-center border-2 border-dashed rounded-lg p-4 transition-colors cursor-pointer',
          dragActive ? 'border-primary bg-primary/5' : 'border-muted-foreground/25',
          error && 'border-destructive/50 bg-destructive/5',
        )}
        onDragEnter={handleDrag}
        onDragLeave={handleDrag}
        onDragOver={handleDrag}
        onDrop={handleDrop}
        onClick={() => fileInputRef.current?.click()}
      >
        <div className="flex flex-col items-center text-center select-none">
          {error ? (
            <span className="text-destructive flex items-center gap-2">
              <AlertCircle className="h-5 w-5" /> {error}
            </span>
          ) : (
            <>
              <UploadCloud className="h-8 w-8 mb-2 text-muted-foreground" />
              <p className="text-sm text-muted-foreground">Drag files here or click to browse</p>
            </>
          )}
        </div>
        <input
          type="file"
          ref={fileInputRef}
          multiple
          accept={accept}
          className="hidden"
          onChange={(e) => {
            if (e.target.files) handleFiles(e.target.files);
          }}
        />
      </div>

      {files && files.length > 0 && (
        <div className="space-y-1 text-sm">
          {files.map((file, idx) => (
            <div
              key={idx}
              className="flex items-center justify-between rounded-md border px-3 py-2"
            >
              <div className="flex items-center gap-2 overflow-hidden">
                <FileText className="h-4 w-4 text-muted-foreground" />
                <span className="truncate">{file.name}</span>
                <span className="text-muted-foreground text-xs">
                  ({(file.size / 1024).toFixed(1)} KB)
                </span>
              </div>
              <button
                type="button"
                className="text-muted-foreground hover:text-destructive"
                onClick={(e) => {
                  e.stopPropagation();
                  const newList = files.filter((_, i) => i !== idx);
                  onFilesChange(newList);
                }}
              >
                <Trash className="h-4 w-4" />
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
