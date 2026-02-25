import { Button } from '@/components/ui/button';
import { BodySmall } from '@/components/typography/brand';
import { Experiment, ExperimentStatus } from '../../../../../types';
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';

interface ActionConfirmationExperimentDialogProps {
  isActionDialogOpen: boolean;
  setIsActionDialogOpen: (open: boolean) => void;
  actionType: 'pause' | 'start' | 'delete';
  experimentToAction: Experiment | null;
  handlePauseExperiment: () => void;
  handleDeleteExperiment: () => void;
  isLoading?: boolean;
}

export const ActionConfirmationExperimentDialog = ({
  isActionDialogOpen,
  setIsActionDialogOpen,
  actionType,
  experimentToAction,
  handlePauseExperiment,
  handleDeleteExperiment,
  isLoading = false,
}: ActionConfirmationExperimentDialogProps) => {
  return (
    <Dialog open={isActionDialogOpen} onOpenChange={setIsActionDialogOpen}>
      <DialogContent className="sm:max-w-[425px]">
        <DialogHeader>
          <DialogTitle>
            {actionType === 'pause'
              ? 'Pause experiment'
              : actionType === 'start'
                ? 'Cannot start experiment'
                : 'Delete experiment'}
          </DialogTitle>
          <BodySmall isSecondary={true}>
            {actionType === 'pause' ? (
              <>
                Are you sure you want to pause this experiment? All impacted traffic will return to
                the current live agent.
              </>
            ) : actionType === 'start' ? (
              <>You must pause the currently running experiment before starting another one.</>
            ) : (
              <>
                Are you sure you want to delete this experiment? This action cannot be undone.
                {experimentToAction?.status === ExperimentStatus.RUNNING && (
                  <span className="block mt-2">
                    All impacted traffic will return to the current live agent.
                  </span>
                )}
              </>
            )}
          </BodySmall>
        </DialogHeader>
        <DialogFooter>
          <Button
            variant="outline"
            onClick={() => setIsActionDialogOpen(false)}
            disabled={isLoading}
          >
            {actionType === 'start' ? 'Close' : 'Cancel'}
          </Button>
          {actionType && actionType !== 'start' && (
            <Button
              variant="destructive"
              onClick={() => {
                if (actionType === 'pause') {
                  handlePauseExperiment();
                } else {
                  handleDeleteExperiment();
                }
              }}
              disabled={isLoading}
            >
              {isLoading ? 'Deleting...' : actionType === 'pause' ? 'Pause' : 'Delete'}
            </Button>
          )}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};
