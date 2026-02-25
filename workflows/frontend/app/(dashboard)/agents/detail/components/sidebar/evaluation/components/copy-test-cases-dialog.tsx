'use client';

import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { ScrollArea } from '@/components/ui/scroll-area';
import useIsMemberRole from '@/hooks/auth/useIsMemberRole';
import { Copy } from 'lucide-react';
import { useState, useEffect } from 'react';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { getAllAgentTemplates } from '@/app/(dashboard)/agents/actions';
import { selectedAgentAtom } from '@/jotai/agents';
import type { AgentTemplate } from '@/app/(dashboard)/agents/types';

export interface CopyTestCasesDialogProps {
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
  onConfirm: (destinationTemplateId: string) => Promise<void>;
  testCaseCount: number;
}

const CopyTestCasesDialog = ({
  isOpen,
  onOpenChange,
  onConfirm,
  testCaseCount,
}: CopyTestCasesDialogProps) => {
  const isMember = useIsMemberRole();
  const [isCopying, setIsCopying] = useState(false);
  const [selectedTemplateId, setSelectedTemplateId] = useState<string>('');
  const [templates, setTemplates] = useState<AgentTemplate[]>([]);
  const [isLoadingTemplates, setIsLoadingTemplates] = useState(false);

  const accessToken = useAtomValue(activeOrgTokenAtom);
  const selectedAgent = useAtomValue(selectedAgentAtom);
  const currentTemplateId = selectedAgent?.agent_template?.id;

  // Fetch agent templates when dialog opens
  useEffect(() => {
    const fetchTemplates = async () => {
      if (!isOpen || !accessToken) return;

      setIsLoadingTemplates(true);
      try {
        const response = await getAllAgentTemplates(accessToken);
        // Filter out the current template
        const filtered = response.agent_templates.filter(
          (t: AgentTemplate) => t.id !== currentTemplateId,
        );
        setTemplates(filtered);
      } catch (error) {
        console.error('Error fetching templates:', error);
      } finally {
        setIsLoadingTemplates(false);
      }
    };

    fetchTemplates();
  }, [isOpen, accessToken, currentTemplateId]);

  // Reset selection when dialog closes
  useEffect(() => {
    if (!isOpen) {
      setSelectedTemplateId('');
    }
  }, [isOpen]);

  async function handleConfirm() {
    if (!selectedTemplateId) return;

    setIsCopying(true);
    try {
      await onConfirm(selectedTemplateId);
      onOpenChange(false);
    } catch (error) {
      console.error('Error copying test cases:', error);
    } finally {
      setIsCopying(false);
    }
  }

  return (
    <Dialog open={isOpen} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <Copy className="h-5 w-5 text-blue-500" />
            Copy test cases
          </DialogTitle>
          <DialogDescription>
            Copy {testCaseCount} test case{testCaseCount !== 1 ? 's' : ''} to another agent
          </DialogDescription>
        </DialogHeader>

        <div className="py-4">
          <div className="space-y-2">
            <label className="text-sm font-medium">Destination Agent</label>
            <Select
              value={selectedTemplateId}
              onValueChange={setSelectedTemplateId}
              disabled={isLoadingTemplates || isCopying}
            >
              <SelectTrigger className="bg-background-secondary">
                <SelectValue placeholder="Select an agent" />
              </SelectTrigger>
              <SelectContent className="max-h-64">
                <ScrollArea className="h-full">
                  {isLoadingTemplates ? (
                    <div className="p-4 text-sm text-muted-foreground">Loading agents...</div>
                  ) : templates.length === 0 ? (
                    <div className="p-4 text-sm text-muted-foreground">
                      No other agents available
                    </div>
                  ) : (
                    templates.map((template) => (
                      <SelectItem key={template.id} value={template.id} className="py-3">
                        {template.name}
                      </SelectItem>
                    ))
                  )}
                </ScrollArea>
              </SelectContent>
            </Select>
          </div>
        </div>

        <DialogFooter className="flex sm:justify-between">
          <DialogClose asChild>
            <Button type="button" variant="outline" disabled={isCopying}>
              Cancel
            </Button>
          </DialogClose>
          <Button
            variant="default"
            onClick={handleConfirm}
            disabled={!selectedTemplateId || isCopying || isMember || isLoadingTemplates}
            className="gap-2"
          >
            {isCopying ? 'Copying...' : 'Copy'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export default CopyTestCasesDialog;
