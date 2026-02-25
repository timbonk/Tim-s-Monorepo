import { useEffect, useState } from 'react';
import { useIsUserInGiga } from '@/hooks/auth/useIsGigaEmployee';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
} from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import {
  Select,
  SelectItem,
  SelectTrigger,
  SelectContent,
  SelectValue,
} from '@/components/ui/select';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom, activeOrgIdAtom } from '@/jotai/auth';
import { toast } from 'sonner';
import { OrgInsightItem, TicketMedium } from '../types';
import { getOrgInsights, createInsightRun } from '../actions';
import { useActiveTeamHeader } from '@/hooks/useTeams';

interface CreateInsightRunModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: () => void;
  ticketMedium: TicketMedium;
}

export const CreateInsightRunModal = ({
  isOpen,
  onClose,
  onSuccess,
  ticketMedium,
}: CreateInsightRunModalProps) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeOrgId = useAtomValue(activeOrgIdAtom);
  const isInGiga = useIsUserInGiga();
  const activeTeamId = useActiveTeamHeader();

  const [insights, setInsights] = useState<OrgInsightItem[]>([]);
  const [selectedInsightId, setSelectedInsightId] = useState<string>('');
  const [isLoading, setIsLoading] = useState(false);
  const [orgIdToSubmit, setOrgIdToSubmit] = useState<string>(activeOrgId ?? '');
  const [startDateOverride, setStartDateOverride] = useState<string>('');

  useEffect(() => {
    if (!isInGiga) {
      setOrgIdToSubmit(activeOrgId ?? '');
    }
  }, [activeOrgId, isInGiga]);

  useEffect(() => {
    const fetchInsights = async () => {
      if (!accessToken || !isOpen) return;
      try {
        const data = await getOrgInsights(
          accessToken,
          activeOrgId ?? undefined,
          ticketMedium,
          activeTeamId,
        );
        setInsights(data);
        if (data.length > 0) setSelectedInsightId(data[0].id);
      } catch (err) {
        console.error('Failed to fetch insights', err);
        toast.error('Failed to load insights list');
      }
    };
    fetchInsights();
  }, [accessToken, isOpen, activeOrgId, ticketMedium, activeTeamId]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!accessToken) return;

    const insight = insights.find((i) => i.id === selectedInsightId);
    if (!insight) return;

    // If the user is allowed to override and provided a value, replace org_id.
    let payloadInsight: OrgInsightItem = { ...insight } as OrgInsightItem;
    if (isInGiga && orgIdToSubmit) {
      payloadInsight.org_id = orgIdToSubmit;
    }
    if (isInGiga && startDateOverride) {
      payloadInsight.start_date_override = startDateOverride;
    }

    setIsLoading(true);
    try {
      await createInsightRun(accessToken, payloadInsight);
      toast.success('Insight run queued successfully');
      onSuccess();
      onClose();
    } catch (error) {
      console.error('Failed to create insight run', error);
      toast.error('Failed to create insight run');
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent className="sm:max-w-[600px]">
        <DialogHeader>
          <DialogTitle>Create Insight Run</DialogTitle>
        </DialogHeader>
        <form onSubmit={handleSubmit}>
          <div className="grid gap-4 py-4">
            <div className="grid grid-cols-4 items-center gap-4">
              <label className="text-right" htmlFor="insight-select">
                Insight
              </label>
              <Select value={selectedInsightId} onValueChange={(val) => setSelectedInsightId(val)}>
                <SelectTrigger id="insight-select" className="col-span-3 bg-background-secondary">
                  <SelectValue placeholder="Select insight" />
                </SelectTrigger>
                <SelectContent>
                  {insights.map((ins) => (
                    <SelectItem key={ins.id} value={ins.id}>
                      {ins.name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            {isInGiga && (
              <div className="grid grid-cols-4 items-center gap-4">
                <label className="text-right" htmlFor="org-submit">
                  Org ID (override)
                </label>
                <Input
                  id="org-submit"
                  value={orgIdToSubmit}
                  onChange={(e) => setOrgIdToSubmit(e.target.value)}
                  className="col-span-3"
                />
              </div>
            )}
            {isInGiga && (
              <div className="grid grid-cols-4 items-center gap-4">
                <label className="text-right" htmlFor="start-date">
                  Lookback start date (override)
                </label>
                <Input
                  id="start-date"
                  type="date"
                  value={startDateOverride}
                  onChange={(e) => setStartDateOverride(e.target.value)}
                  className="col-span-3"
                />
              </div>
            )}
          </div>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={onClose} disabled={isLoading}>
              Cancel
            </Button>
            <Button type="submit" disabled={isLoading || !selectedInsightId}>
              {isLoading ? 'Creating...' : 'Create'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
};
