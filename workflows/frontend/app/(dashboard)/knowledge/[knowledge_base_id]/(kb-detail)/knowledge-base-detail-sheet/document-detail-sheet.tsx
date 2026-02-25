'use client';

import { LinkConfirmationModal } from '../../../shared/link-confirmation-modal';
import { KBDocument } from '../../../types';
import { DocumentActions } from './components/document-actions';
import { DocumentDetails } from './components/document-details';
import { DocumentVersionTimeline } from './components/document-version-timeline';
import { Sheet, SheetContent, SheetHeader } from '@/components/ui/sheet';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Textarea } from '@/components/ui/textarea';
import { useDocumentVersions } from '@/app/(dashboard)/knowledge/page.state';
import { cn } from '@/lib/utils';
import { useState, useEffect, useRef } from 'react';
import ReactMarkdown from 'react-markdown';

// EditableTitle component
interface EditableTitleProps {
  title: string;
  isEditing: boolean;
  onChange: (value: string) => void;
}

const EditableTitle = ({ title, isEditing, onChange }: EditableTitleProps) => {
  const [editableTitle, setEditableTitle] = useState(title);

  useEffect(() => {
    setEditableTitle(title);
  }, [title]);

  function handleChange(e: React.ChangeEvent<HTMLInputElement>) {
    const newTitle = e.target.value.trim();
    setEditableTitle(newTitle);
    onChange(newTitle);
  }

  function handleOnBlur() {
    if (editableTitle.trim().length === 0) {
      setEditableTitle('Untitled');
      onChange('Untitled');
    }
  }

  return (
    <input
      type="text"
      value={editableTitle}
      onChange={handleChange}
      onBlur={handleOnBlur}
      className={cn(
        'text-2xl font-bold bg-transparent outline-none w-[80%] p-2',
        isEditing
          ? 'border border-transparent hover:border-input rounded-sm px-2'
          : 'border-transparent',
      )}
      readOnly={!isEditing}
    />
  );
};

// Main DocumentSheet component
interface DocumentSheetProps {
  document: KBDocument | null;
  knowledgeBaseId: string;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSave?: (document: KBDocument) => Promise<void>;
  onDelete?: (document: KBDocument) => Promise<void>;
}

export const DocumentSheet = ({
  document,
  knowledgeBaseId,
  open,
  onOpenChange,
  onSave,
  onDelete,
}: DocumentSheetProps) => {
  const [isEditing, setIsEditing] = useState(false);
  const [editableTitle, setEditableTitle] = useState(document?.title || '');
  const [editableContent, setEditableContent] = useState(document?.content || '');
  const [editableTags, setEditableTags] = useState<string[]>(document?.tags || []);
  const [newTag, setNewTag] = useState('');
  const [isSaving, setIsSaving] = useState(false);
  const [showSaveDialog, setShowSaveDialog] = useState(false);
  const [activeTab, setActiveTab] = useState<'preview' | 'edit' | 'history'>('preview');
  const [underlineStyle, setUnderlineStyle] = useState({ left: 0, width: 0 });
  const [linkModalState, setLinkModalState] = useState<{ isOpen: boolean; url: string }>({
    isOpen: false,
    url: '',
  });
  const [showDeleteDialog, setShowDeleteDialog] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const tabsListRef = useRef<HTMLDivElement | null>(null);
  const { data: versionsData, isLoading: isVersionsLoading } = useDocumentVersions(
    knowledgeBaseId,
    document?.id || '',
    1,
    20,
    open,
  );

  useEffect(() => {
    if (document) {
      setEditableTitle(document.title);
      setEditableContent(document.content);
      setEditableTags(document.tags);
      setIsEditing(false);
      setActiveTab('preview');
    }
  }, [document]);

  useEffect(() => {
    if (!tabsListRef.current) return;

    const activeButton = tabsListRef.current.querySelector('[data-state="active"]');
    if (activeButton instanceof HTMLElement) {
      const rect = activeButton.getBoundingClientRect();
      const listRect = tabsListRef.current.getBoundingClientRect();
      const left = rect.left - listRect.left + tabsListRef.current.scrollLeft;
      const width = rect.width;
      setUnderlineStyle({ left, width });
    }
  }, [activeTab, document]);

  async function handleSave() {
    if (!document || !onSave) return;
    setShowSaveDialog(false);
    setIsSaving(true);
    try {
      await onSave({
        ...document,
        title: editableTitle,
        content: editableContent,
        tags: editableTags,
        updated_at: Date.now(),
      });
      setIsEditing(false);
      setActiveTab('preview');
    } catch (error) {
      console.error('Failed to save:', error);
    } finally {
      setIsSaving(false);
    }
  }

  function handleLinkClick(url: string) {
    setLinkModalState({ isOpen: true, url });
  }

  function handleOpenLink() {
    window.open(linkModalState.url, '_blank');
    setLinkModalState({ isOpen: false, url: '' });
  }

  async function handleDelete() {
    if (!document || !onDelete) return;
    setShowDeleteDialog(false);
    setIsDeleting(true);
    try {
      await onDelete(document);
      onOpenChange(false);
    } catch (error) {
      console.error('Failed to delete:', error);
    } finally {
      setIsDeleting(false);
    }
  }

  function handleAddTag() {
    if (newTag && !editableTags.includes(newTag)) {
      setEditableTags([...editableTags, newTag]);
      setNewTag('');
    }
  }

  function handleOpenChange(open: boolean) {
    onOpenChange(open);
    setIsEditing(false);
  }

  function handleRemoveTag(tagToRemove: string) {
    setEditableTags(editableTags.filter((tag) => tag !== tagToRemove));
  }

  function handleTitleChange(newTitle: string) {
    setEditableTitle(newTitle);
  }

  if (!document) return null;

  return (
    <Sheet open={open} onOpenChange={handleOpenChange}>
      <SheetContent className="w-full sm:max-w-xl md:max-w-2xl lg:max-w-3xl overflow-y-auto">
        <div className="flex flex-col h-full">
          <SheetHeader className="space-y-6 pb-6">
            <div className="w-full">
              <EditableTitle
                title={editableTitle}
                isEditing={isEditing}
                onChange={handleTitleChange}
              />
            </div>
            <DocumentDetails
              document={document}
              isEditing={isEditing}
              editableTags={editableTags}
              newTag={newTag}
              setNewTag={setNewTag}
              handleAddTag={handleAddTag}
              handleRemoveTag={handleRemoveTag}
              handleLinkClick={handleLinkClick}
            />
          </SheetHeader>

          <Tabs
            value={activeTab}
            defaultValue="preview"
            className="flex-1 mt-2"
            onValueChange={(value) => {
              setActiveTab(value as 'preview' | 'edit' | 'history');
              setIsEditing(value === 'edit');
            }}
          >
            <div className="flex items-center justify-between mb-4">
              <div className="relative border-b border-border">
                <TabsList
                  className="flex justify-start bg-transparent p-0 rounded-none border-none relative"
                  ref={tabsListRef}
                >
                  <TabsTrigger
                    value="preview"
                    className="relative data-[state=active]:text-primary data-[state=inactive]:text-secondary data-[state=active]:shadow-none data-[state=active]:bg-transparent rounded-none transition-colors w-max mr-6"
                  >
                    Preview
                  </TabsTrigger>
                  <TabsTrigger
                    value="edit"
                    className="relative data-[state=active]:text-primary data-[state=inactive]:text-secondary data-[state=active]:shadow-none data-[state=active]:bg-transparent rounded-none transition-colors w-max mr-6"
                  >
                    Edit
                  </TabsTrigger>
                  <TabsTrigger
                    value="history"
                    className="relative data-[state=active]:text-primary data-[state=inactive]:text-secondary data-[state=active]:shadow-none data-[state=active]:bg-transparent rounded-none transition-colors w-max"
                  >
                    History
                  </TabsTrigger>
                  <div
                    className="absolute bottom-0 h-[3px] bg-primary transition-all duration-300 ease-out pointer-events-none"
                    style={{
                      left: `${underlineStyle.left}px`,
                      width: `${underlineStyle.width}px`,
                    }}
                  />
                </TabsList>
              </div>
              <DocumentActions
                isEditing={isEditing}
                canDelete={Boolean(onDelete)}
                showSaveDialog={showSaveDialog}
                setShowSaveDialog={setShowSaveDialog}
                handleSave={handleSave}
                isSaving={isSaving}
                showDeleteDialog={showDeleteDialog}
                setShowDeleteDialog={setShowDeleteDialog}
                handleDelete={handleDelete}
                isDeleting={isDeleting}
              />
            </div>

            <TabsContent
              value="preview"
              className="flex-1 rounded-md border bg-muted/50 p-6 overflow-auto min-h-[600px]"
            >
              <div className="prose prose-invert min-h-[600px] overflow-auto">
                <ReactMarkdown>{editableContent}</ReactMarkdown>
              </div>
            </TabsContent>

            <TabsContent value="edit" className="flex-1">
              <Textarea
                value={editableContent}
                onChange={(e) => setEditableContent(e.target.value)}
                className="min-h-[600px] font-mono"
                placeholder="Enter markdown content..."
              />
            </TabsContent>
            <TabsContent value="history" className="flex-1 rounded-md border bg-muted/50 p-6">
              <DocumentVersionTimeline
                logs={versionsData?.versions || []}
                isLoading={isVersionsLoading}
              />
            </TabsContent>
          </Tabs>
        </div>
      </SheetContent>
      <LinkConfirmationModal
        isOpen={linkModalState.isOpen}
        onOpenLink={handleOpenLink}
        onCancel={() => setLinkModalState({ isOpen: false, url: '' })}
        url={linkModalState.url}
      />
    </Sheet>
  );
};
