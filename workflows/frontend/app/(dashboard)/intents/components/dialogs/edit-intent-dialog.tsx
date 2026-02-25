import { useState, useEffect, useMemo } from 'react';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { useUpdateIntent } from '../../page.state';
import { Intent } from '../../types';
import { UNCATEGORIZED_INTENT_NAME } from '../../constants';

interface EditIntentDialogProps {
  isOpen: boolean;
  onClose: () => void;
  intent: Intent;
  existingIntents: Intent[];
}

const EditIntentDialog: React.FC<EditIntentDialogProps> = ({
  isOpen,
  onClose,
  intent,
  existingIntents,
}) => {
  const [name, setName] = useState(intent.name);
  const [description, setDescription] = useState(intent.description);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const updateIntent = useUpdateIntent();
  const isUncategorized = intent.name === UNCATEGORIZED_INTENT_NAME;

  useEffect(() => {
    setName(intent.name);
    setDescription(intent.description);
  }, [intent]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim() || isUncategorized) return;

    setIsSubmitting(true);
    try {
      await updateIntent.mutateAsync({
        id: intent.id,
        name: name.trim(),
        description: description.trim(),
      });
      onClose();
    } catch (error) {
      console.error('Failed to update intent:', error);
    } finally {
      setIsSubmitting(false);
    }
  };

  const trimmedName = name.trim();
  const trimmedDescription = description.trim();

  const isNameTaken = useMemo(() => {
    if (trimmedName === intent.name.trim()) return false; // unchanged name
    if (!trimmedName) return false;

    const loweredName = trimmedName.toLowerCase();

    return existingIntents.some((it) => {
      if (it.id === intent.id) return false; // ignore self
      const candidateName = (it.name ?? '?').trim().toLowerCase();
      return (
        candidateName === loweredName &&
        (it.agent_template_id ?? null) === (intent.agent_template_id ?? null)
      );
    });
  }, [existingIntents, trimmedName, intent]);

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Edit Intent</DialogTitle>
        </DialogHeader>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="name">Name</Label>
            <Input
              id="name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Enter intent name"
              required
              disabled={isUncategorized}
            />
            {isNameTaken && (
              <p className="text-sm text-red-500">This intent name is already taken</p>
            )}
          </div>
          <div className="space-y-2">
            <Label htmlFor="description">Description</Label>
            <Textarea
              id="description"
              value={description}
              onChange={(e) => {
                setDescription(e.target.value);
              }}
              placeholder="Enter intent description (minimum 10 characters)"
              rows={3}
              disabled={isUncategorized}
            />
          </div>
          <div className="flex justify-end space-x-2">
            <Button type="button" variant="outline" onClick={onClose}>
              Cancel
            </Button>
            <Button
              type="submit"
              disabled={
                isSubmitting ||
                !name.trim() ||
                isNameTaken ||
                isUncategorized ||
                trimmedDescription.length < 10
              }
            >
              Save Changes
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
};

export default EditIntentDialog;
