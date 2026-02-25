import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
import { BodySmall } from '@/components/typography/brand';
import { formatDate } from '@/lib/formatters/formatDate';
import { Agent } from '../../../types';
import { AgentVersionUpdatedBy } from '../../../types';
import { useAuthInfo } from '@propelauth/react';

interface DifferentEditorWarningDialogProps {
  isOpen: boolean;
  onClose: () => void;
  onCancel: () => void;
  onContinue: (isEdit: boolean, isSave: boolean) => void;
  selectedAgent: Agent | null;
}

export const DifferentEditorWarningDialog = ({
  isOpen,
  onClose,
  onCancel,
  onContinue,
  selectedAgent,
}: DifferentEditorWarningDialogProps) => {
  const { userClass } = useAuthInfo();
  const isAgentLocked =
    selectedAgent?.user_logs?.last_locked_by_id &&
    selectedAgent?.user_logs.last_locked_by_id !== userClass?.userId;

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent className="min-w-[600px]">
        <DialogHeader>
          <DialogTitle>New editor warning</DialogTitle>
        </DialogHeader>
        <BodySmall isSecondary={true} className="pb-4">
          {selectedAgent?.user_logs?.last_locked_by_name ? (
            selectedAgent.user_logs.last_locked_by_name === AgentVersionUpdatedBy.SYSTEM_UPDATE ? (
              <>
                This agent was last edited by an internal system process{' '}
                {selectedAgent?.user_logs?.last_edited_date &&
                  formatDate(selectedAgent.user_logs.last_edited_date, true)}
              </>
            ) : (
              <>
                Warning: This agent was last edited by {selectedAgent.user_logs.last_edited_by_name}
                {selectedAgent?.user_logs?.last_edited_date && (
                  <> on {formatDate(selectedAgent.user_logs.last_edited_date, true)}</>
                )}
              </>
            )
          ) : (
            'Warning: This agent was last edited by another user'
          )}
          . Only one user may edit an agent at a time. How would you like to proceed?
        </BodySmall>
        <DialogFooter className="flex flex-col gap-2 sm:flex-row sm:justify-end">
          <div className="flex gap-2 justify-start w-full">
            <Button variant="outline" size="sm" onClick={onCancel} className="border-neutral-700">
              Cancel
            </Button>
          </div>
          <div className="flex gap-2">
            {!selectedAgent?.is_draft && (
              <TooltipProvider>
                <Tooltip>
                  <TooltipTrigger asChild>
                    <Button variant="outline" size="sm" onClick={() => onContinue(false, false)}>
                      View draft
                    </Button>
                  </TooltipTrigger>
                  <TooltipContent>
                    View the draft agent in read-only mode without editing capabilities
                  </TooltipContent>
                </Tooltip>
              </TooltipProvider>
            )}
            {isAgentLocked && selectedAgent?.is_draft && (
              <TooltipProvider>
                <Tooltip>
                  <TooltipTrigger asChild>
                    <Button variant="outline" size="sm" onClick={() => onContinue(true, true)}>
                      <span className="flex gap-2 items-center">Save copy & edit agent</span>
                    </Button>
                  </TooltipTrigger>
                  <TooltipContent>
                    Create a new version to preserve current changes, then unlock the agent for
                    editing
                  </TooltipContent>
                </Tooltip>
              </TooltipProvider>
            )}
            <TooltipProvider>
              <Tooltip>
                <TooltipTrigger asChild>
                  <Button variant="default" size="sm" onClick={() => onContinue(true, false)}>
                    Edit draft
                  </Button>
                </TooltipTrigger>
                <TooltipContent>
                  Take control of the draft agent and begin editing (other user's session will be
                  ended)
                </TooltipContent>
              </Tooltip>
            </TooltipProvider>
          </div>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};
