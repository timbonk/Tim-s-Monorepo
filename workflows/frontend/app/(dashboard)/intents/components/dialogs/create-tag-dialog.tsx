'use client';

import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
} from '@/components/ui/dialog';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { useAtomValue } from 'jotai';
import { useState, useCallback, useEffect } from 'react';
import { toast } from 'sonner';
import { useAddTag, useGetAllIntents } from '../../page.state';
import { Tag, Intent } from '../../types';
import { DEFAULT_TAG } from '../../constants';
import { Label } from '@/components/ui/label';
import { Input } from '@/components/ui/input';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import useIsMemberRole from '@/hooks/auth/useIsMemberRole';
import { Body } from '@/components/typography/brand';
import { cn } from '@/lib/utils';

// Types for component props
interface CreateTagDialogProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: (tag: Tag) => void;
  existingTags?: Tag[];
}

// Main Dialog Component
const CreateTagDialog = ({ isOpen, onClose, onSuccess, existingTags }: CreateTagDialogProps) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const [tag, setTag] = useState<Tag>(DEFAULT_TAG);
  const isMember = useIsMemberRole();

  const { mutateAsync: addTag, isPending: isCreating } = useAddTag();
  const { data: intents, isLoading: isLoadingIntents } = useGetAllIntents();

  // Set default intent when dialog opens
  useEffect(() => {
    if (intents?.length) {
      const uncategorizedIntent = intents.find((intent) => intent.name === 'Uncategorized');
      const defaultIntent = uncategorizedIntent || intents[0];
      if (defaultIntent?.id) {
        setTag((prev) => ({ ...prev, intent_id: defaultIntent.id }));
      }
    }
  }, [intents, isOpen]);

  // Handle form submission
  const handleSubmit = useCallback(async () => {
    if (!accessToken || !tag.name || !tag.description) {
      toast.error('Please provide a unique name and description');
      return;
    }

    // Prevent duplicate tag names for the same intent
    const isDuplicate = existingTags?.some(
      (t) => t.name === tag.name && t.intent_id === tag.intent_id,
    );
    if (isDuplicate) {
      toast.error('A tag with this name already exists for the selected intent');
      return;
    }

    try {
      await addTag({
        id: '', // ID will be assigned by backend
        name: tag.name,
        description: tag.description,
        intent_id: tag.intent_id,
      });
      onSuccess(tag);
      handleClose();
    } catch (error) {
      const errorMessage = error instanceof Error ? error.message : 'Failed to add tag';
      toast.error(errorMessage);
    }
  }, [tag, accessToken, addTag, onSuccess, existingTags]);

  // Reset state and close dialog
  const handleClose = useCallback(() => {
    setTag(DEFAULT_TAG);
    onClose();
  }, [onClose]);

  // Handle intent selection
  const handleIntentChange = useCallback((intentId: string) => {
    setTag((prevState: Tag) => ({ ...prevState, intent_id: intentId }));
  }, []);

  return (
    <Dialog open={isOpen} onOpenChange={handleClose}>
      <DialogContent className="sm:max-w-[525px] max-h-[90vh] flex flex-col">
        <DialogHeader className="border-b pb-4">
          <DialogTitle className="text-xl">Add a new tag</DialogTitle>
        </DialogHeader>
        <div
          className="space-y-6 pb-6 flex-1 overflow-y-auto"
          style={{
            msOverflowStyle: 'none',
            scrollbarWidth: 'none',
          }}
        >
          <div className="space-y-2">
            <Label htmlFor="intent" className="text-base">
              Intent
            </Label>
            <Select
              value={tag.intent_id}
              onValueChange={handleIntentChange}
              disabled={isLoadingIntents}
            >
              <SelectTrigger className="h-12 bg-background-secondary">
                <SelectValue
                  placeholder={isLoadingIntents ? 'Loading intents...' : 'Select an intent'}
                  className={cn(!tag.intent_id && 'text-muted-foreground')}
                />
              </SelectTrigger>
              <SelectContent>
                {intents
                  ?.filter((intent: Intent): intent is Intent & { id: string } =>
                    Boolean(intent.id),
                  )
                  .map((intent, index) => (
                    <SelectItem key={intent.id} value={intent.id}>
                      <div>
                        <Body>{intent.name}</Body>
                      </div>
                    </SelectItem>
                  ))}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-2">
            <Label htmlFor="name" className="text-base">
              Name
            </Label>
            <Input
              id="name"
              placeholder="E.g. Competitor mentioned"
              value={tag.name}
              onChange={(e) =>
                setTag((prevState: Tag) => ({
                  ...prevState,
                  name: e.target.value,
                }))
              }
              className="h-12"
              required
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="description" className="text-base">
              When should this tag be applied?
            </Label>
            <Input
              id="description"
              placeholder="E.g. When the customer mentions 'competitors'"
              value={tag.description}
              onChange={(e) =>
                setTag((prevState: Tag) => ({
                  ...prevState,
                  description: e.target.value,
                }))
              }
              className="h-12"
              required
            />
          </div>
        </div>
        <DialogFooter className="border-t pt-4">
          <Button variant="outline" onClick={handleClose}>
            Cancel
          </Button>
          <Button
            onClick={handleSubmit}
            disabled={
              isMember ||
              !tag.name ||
              !tag.description ||
              isCreating ||
              // Only consider duplicate if another tag with SAME intent has same name
              existingTags?.some((t) => t.name === tag.name && t.intent_id === tag.intent_id) ||
              isLoadingIntents
            }
          >
            {isCreating ? 'Creating...' : 'Create tag'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export default CreateTagDialog;
