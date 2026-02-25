'use client';

import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
} from '@/components/ui/dialog';
import { Tag, Intent } from '../../types';
import { useUpdateTag, useGetAllIntents } from '../../page.state';
import { useState } from 'react';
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

interface EditTagDialogProps {
  isOpen: boolean;
  onClose: () => void;
  tag: Tag;
  existingTags: Tag[];
}

const EditTagDialog = ({ isOpen, onClose, tag, existingTags }: EditTagDialogProps) => {
  const { mutateAsync: updateTag, isPending: isSaving } = useUpdateTag();
  const { data: intents, isLoading: isLoadingIntents } = useGetAllIntents();
  const [updatedTag, setUpdatedTag] = useState<Tag>(tag);
  const isMember = useIsMemberRole();

  async function handleSave() {
    try {
      await updateTag(updatedTag);
      onClose();
    } catch (error) {
      console.log(error);
    }
  }

  // Handle intent selection
  const handleIntentChange = (intentId: string) => {
    setUpdatedTag((prevState: Tag) => ({ ...prevState, intent_id: intentId }));
  };

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Edit tag</DialogTitle>
        </DialogHeader>
        <div
          className="space-y-6 py-6 flex-1 overflow-y-auto"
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
              value={updatedTag.intent_id || ''}
              onValueChange={handleIntentChange}
              disabled={isLoadingIntents}
            >
              <SelectTrigger className="h-12 bg-background-secondary">
                <SelectValue
                  placeholder={isLoadingIntents ? 'Loading intents...' : 'Select an intent'}
                />
              </SelectTrigger>
              <SelectContent>
                {intents
                  ?.filter((intent: Intent): intent is Intent & { id: string } =>
                    Boolean(intent.id),
                  )
                  .map((intent) => (
                    <SelectItem key={intent.id} value={intent.id}>
                      <Body>{intent.name}</Body>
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
              value={updatedTag.name}
              onChange={(e) =>
                setUpdatedTag((prevState: Tag) => ({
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
              Description
            </Label>
            <Input
              id="description"
              placeholder="E.g. When the customer mentions 'competitors'"
              value={updatedTag.description}
              onChange={(e) =>
                setUpdatedTag((prevState: Tag) => ({
                  ...prevState,
                  description: e.target.value,
                }))
              }
              className="h-12"
              required
            />
          </div>
        </div>
        <DialogFooter className="flex flex-col-reverse sm:flex-row">
          <Button variant="outline" onClick={onClose}>
            Cancel
          </Button>
          <Button
            onClick={handleSave}
            disabled={
              isMember ||
              isSaving ||
              // If name or intent changed, ensure no duplicate in same intent
              ((updatedTag.name !== tag.name || updatedTag.intent_id !== tag.intent_id) &&
                existingTags.some(
                  (t) =>
                    t.id !== updatedTag.id &&
                    t.name === updatedTag.name &&
                    t.intent_id === updatedTag.intent_id,
                )) ||
              JSON.stringify(tag) === JSON.stringify(updatedTag) ||
              isLoadingIntents
            }
          >
            {isSaving ? 'Saving...' : 'Save'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export default EditTagDialog;
