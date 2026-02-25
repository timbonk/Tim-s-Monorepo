import { useMemo, useState } from 'react';
import { Agent, AgentVersionUpdatedBy } from '@/app/(dashboard)/agents/types';
import { deriveFetchChannel } from '@/app/(dashboard)/agents/utils/deriveChannel';
import { cn } from '@/lib/utils';
import { Lock, Unlock } from 'lucide-react';
import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from '@/components/ui/dialog';
import { useAtom, useAtomValue, useSetAtom } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { isDevModeAtom, selectedAgentAtom, selectedChannelAtom } from '@/jotai/agents';
import { getAgent, unlockAgent } from '@/app/(dashboard)/agents/actions';
import useGetFullName from '@/hooks/auth/useGetFullName';
import { toast } from 'sonner';
import { BodySmall } from '@/components/typography/brand';

interface AgentLockedByIndicatorProps {
  agent: Agent;
}

export const AgentLockedByIndicator = ({ agent }: AgentLockedByIndicatorProps) => {
  const [isDialogOpen, setIsDialogOpen] = useState(false);
  const [isUnlocking, setIsUnlocking] = useState(false);
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const isDevMode = useAtomValue(isDevModeAtom);
  const channel = useAtomValue(selectedChannelAtom);
  const fullName = useGetFullName();

  const lastLockedByName = agent?.user_logs?.last_locked_by_name;
  const isSystemUpdate = lastLockedByName === AgentVersionUpdatedBy.SYSTEM_UPDATE;
  const isDraft = selectedAgent?.is_draft;

  const handleUnlockAgent = async () => {
    if (!accessToken || !selectedAgent?.id) {
      toast.error('Unable to unlock agent. Please try again.');
      return;
    }

    setIsUnlocking(true);
    try {
      await unlockAgent(accessToken, selectedAgent.id, fullName);
      const response = await getAgent(
        accessToken,
        selectedAgent.id,
        isDevMode,
        deriveFetchChannel(selectedAgent, channel),
      );
      setSelectedAgent(response);
      toast.success('Agent unlocked successfully');
      setIsDialogOpen(false);
    } catch (error) {
      toast.error('Failed to unlock agent. Please try again.');
    } finally {
      setIsUnlocking(false);
    }
  };

  return (
    <>
      <div
        className={cn(
          '-ml-0.5 flex items-start gap-2 transition-colors',
          isDraft ? 'hover:text-secondary cursor-pointer' : 'cursor-default',
        )}
        onClick={isDraft ? () => setIsDialogOpen(true) : undefined}
      >
        <Lock className="h-3 w-3 text-primary flex-shrink-0 mt-1" />
        <BodySmall>
          {isDraft ? 'Locked' : 'Last locked by'}:{' '}
          {isSystemUpdate ? 'Internal system' : lastLockedByName}
        </BodySmall>
      </div>

      <Dialog open={isDialogOpen} onOpenChange={setIsDialogOpen}>
        <DialogContent className="sm:max-w-[425px]">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <Lock className="h-5 w-5" />
              Unlock Agent
            </DialogTitle>
            <BodySmall isSecondary={true} className="py-4">
              This agent is currently{' '}
              {agent?.user_logs?.last_locked_by_name === fullName
                ? "locked and being edited by you. Click 'Unlock agent' if you are having any issues"
                : isSystemUpdate
                  ? 'locked due to an internal system update'
                  : `locked and being edited by ${lastLockedByName}`}
              . Unlocking the agent will allow you to take control and make changes.
            </BodySmall>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setIsDialogOpen(false)} disabled={isUnlocking}>
              Cancel
            </Button>
            <Button onClick={handleUnlockAgent} disabled={isUnlocking} variant={'default'}>
              {isUnlocking ? (
                <>
                  <Unlock className="h-4 w-4" />
                  Unlocking...
                </>
              ) : (
                <>
                  <Unlock className="h-4 w-4" />
                  Unlock Agent
                </>
              )}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
};
