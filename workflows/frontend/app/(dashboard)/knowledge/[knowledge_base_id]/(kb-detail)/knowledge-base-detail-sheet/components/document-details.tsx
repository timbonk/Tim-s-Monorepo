'use client';

import { KBDocument } from '../../../../types';
import Button from '@/app/components/button';
import { Badge } from '@/components/ui/badge';
import { Input } from '@/components/ui/input';
import { Calendar, X } from 'lucide-react';

// Move the formatDate function here or create a separate utils file
const formatDate = (milliseconds: number): string => {
  const date = new Date(milliseconds);
  return date.toLocaleString('en-US', {
    weekday: 'short',
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
    hour12: true,
  });
};

interface DocumentDetailsProps {
  document: KBDocument;
  isEditing: boolean;
  editableTags: string[];
  newTag: string;
  setNewTag: (value: string) => void;
  handleAddTag: () => void;
  handleRemoveTag: (tag: string) => void;
  handleLinkClick: (url: string) => void;
}

export const DocumentDetails = ({
  document,
  isEditing,
  editableTags,
  newTag,
  setNewTag,
  handleAddTag,
  handleRemoveTag,
  handleLinkClick,
}: DocumentDetailsProps) => {
  return (
    <div className="flex flex-col space-y-4 text-sm text-muted-foreground">
      <div className="flex items-center gap-6">
        <div className="flex items-center gap-2">
          <Calendar className="h-4 w-4" />
          <span>Created: {formatDate(document.created_at)}</span>
        </div>
        <div className="flex items-center gap-2">
          <Calendar className="h-4 w-4" />
          <span>Updated: {formatDate(document.updated_at)}</span>
        </div>
      </div>

      {document.source && (
        <div className="flex items-center gap-2">
          <span className="font-medium">Source:</span>
          <a
            href="#"
            className="text-blue-500 hover:underline"
            onClick={(e) => {
              e.preventDefault();
              handleLinkClick(document.source!);
            }}
          >
            {document.source}
          </a>
        </div>
      )}

      <div className="flex flex-col gap-3 pt-2">
        <span className="font-medium">Tags:</span>
        <div className="flex flex-wrap gap-2">
          {editableTags.map((tag: string) => (
            <Badge key={tag} variant="secondary" className="px-2 py-0.5">
              {tag}
              {isEditing && (
                <button
                  onClick={() => handleRemoveTag(tag)}
                  className="ml-2 text-muted-foreground hover:text-foreground"
                >
                  <X className="h-3 w-3" />
                </button>
              )}
            </Badge>
          ))}
          {isEditing && (
            <div className="flex items-center gap-2">
              <Input
                value={newTag}
                onChange={(e) => setNewTag(e.target.value)}
                placeholder="Add new tag"
                className="w-32"
              />
              <Button onClick={handleAddTag} size="small">
                Add
              </Button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
