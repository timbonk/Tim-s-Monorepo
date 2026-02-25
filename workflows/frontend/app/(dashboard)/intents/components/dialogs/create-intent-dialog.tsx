import { useState, useMemo } from 'react';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { ScrollArea } from '@/components/ui/scroll-area';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { useAddIntent } from '../../page.state';
import { toast } from 'sonner';
import { useAgentTemplates } from '../../page.state';
import { Intent } from '../../types';
import { AgentTemplate } from '../../../agents/types';
import { useActiveTeamHeader } from '@/hooks/useTeams';

interface CreateIntentDialogProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: () => void;
  existingIntents: Intent[];
}

const CreateIntentDialog: React.FC<CreateIntentDialogProps> = ({
  isOpen,
  onClose,
  onSuccess,
  existingIntents,
}) => {
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const GLOBAL_VALUE = '__global__';
  const [selectedTemplateId, setSelectedTemplateId] = useState<string | null>(null); // null => Global

  // Fetch templates for dropdown
  const { data: agentTemplatesResp, isLoading: isLoadingTemplates } = useAgentTemplates();
  const templates: AgentTemplate[] = agentTemplatesResp?.agent_templates || [];
  const addIntent = useAddIntent();
  const activeTeamId = useActiveTeamHeader();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;

    setIsSubmitting(true);
    try {
      await addIntent.mutateAsync({
        name: name.trim(),
        description: description.trim(),
        agent_template_id: selectedTemplateId, // null or id
        team_id: activeTeamId,
      });
      setName('');
      setDescription('');
      setSelectedTemplateId(null);

      onSuccess();
    } catch (error) {
      toast.error('Failed to create intent.');
      console.error('Failed to create intent:', error);
    } finally {
      setIsSubmitting(false);
    }
  };

  // Memoised duplicate-name check so it only recalculates when its real
  // dependencies change (name, scope, or intents list). We also cache the
  // lowercase value of the trimmed name to avoid repeating that string
  // allocation for every intent in the .some loop.
  const trimmedName = name.trim();
  const trimmedDescription = description.trim();
  const isNameTaken = useMemo(() => {
    // Empty name cannot collide
    if (!trimmedName) return false;

    const loweredName = trimmedName.toLowerCase();

    return existingIntents.some((it) => {
      const candidateName = (it.name ?? '?').trim().toLowerCase();
      return candidateName === loweredName && (it.agent_template_id ?? null) === selectedTemplateId;
    });
  }, [existingIntents, trimmedName, selectedTemplateId]);

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Create Intent</DialogTitle>
        </DialogHeader>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-2">
            <Label>Scope</Label>
            <Select
              value={selectedTemplateId ?? GLOBAL_VALUE}
              onValueChange={(val: string) =>
                setSelectedTemplateId(val === GLOBAL_VALUE ? null : val)
              }
              disabled={isLoadingTemplates}
            >
              <SelectTrigger className="h-11">
                <SelectValue placeholder="Global (default)" />
              </SelectTrigger>
              <SelectContent className="max-h-64">
                <ScrollArea className="h-full">
                  <SelectItem value={GLOBAL_VALUE} className="py-3">
                    Global (all agents)
                  </SelectItem>
                  {templates.map((tpl: AgentTemplate) => (
                    <SelectItem key={tpl.id} value={tpl.id} className="py-3">
                      {tpl.name}
                    </SelectItem>
                  ))}
                </ScrollArea>
              </SelectContent>
            </Select>
          </div>

          <div className="space-y-2">
            <Label htmlFor="name">Name</Label>
            <Input
              id="name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Enter intent name"
              required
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
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Enter intent description (minimum 10 characters)"
              rows={3}
            />
          </div>
          <div className="flex justify-end space-x-2">
            <Button type="button" variant="outline" onClick={onClose}>
              Cancel
            </Button>
            <Button
              type="submit"
              disabled={
                isSubmitting || !name.trim() || isNameTaken || trimmedDescription.length < 10
              }
            >
              Create
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
};

export default CreateIntentDialog;
