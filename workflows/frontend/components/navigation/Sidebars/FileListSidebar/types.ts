export interface FileItem {
  name: string;
  type: string;
  component?: string | (({ value, onChange, isLoading }: any) => JSX.Element);
  isDevModeOnly?: boolean;
  medium?: string[]; // Add medium property to match agent types
  isDefault?: boolean; // Add this to identify files that can't be deleted
  canDelete?: boolean; // Add this to indicate files that can be deleted
  has_diff_changes?: boolean; // Add this to track diff changes
  // Optional shared scenario metadata injected for scenario files
  is_shared?: boolean;
  template_id?: string;
  version_id?: string;
}

// Updated to support nested folders
export interface FolderItem {
  name: string;
  files?: FileItem[]; // Make files optional
  folders?: FolderItem[];
  isDevModeOnly?: boolean;
  canAddFiles?: boolean;
  addFileHandler?: (folderPath: string) => void;
  has_diff_changes?: boolean;
}
