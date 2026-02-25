import { AlertTriangle, RefreshCw } from 'lucide-react';

export const FailedSimulationCard = () => {
  return (
    <div className="space-y-4">
      {/* Header with icon */}
      <div className="flex items-center gap-3">
        <div className="w-10 h-10 rounded-full bg-red-950/30 border border-red-900/50 flex items-center justify-center">
          <AlertTriangle className="h-5 w-5 text-red-400" />
        </div>
        <div>
          <h5 className="text-sm font-medium text-foreground">Simulation Failed to Start</h5>
          <p className="text-xs text-muted-foreground">No conversation was generated</p>
        </div>
      </div>

      {/* Simple message card */}
      <div className="rounded-lg border border-red-900/30 bg-red-950/10 p-4 space-y-3">
        <p className="text-sm text-red-100/90 leading-relaxed">
          This simulation encountered an error and couldn't start. Please try running the test
          again.
        </p>

        <div className="flex items-center gap-2 text-xs text-red-200/70">
          <RefreshCw className="h-3 w-3" />
          <span>If the issue persists after multiple retries, please contact support.</span>
        </div>
      </div>
    </div>
  );
};
