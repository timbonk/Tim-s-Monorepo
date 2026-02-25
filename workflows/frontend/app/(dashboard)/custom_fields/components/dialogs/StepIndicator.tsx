import React from 'react';
import { Check } from 'lucide-react';
import { cn } from '@/lib/utils';
import { FormStep, STEP_LABELS } from '../../types/constants';

interface StepIndicatorProps {
  currentStep: FormStep;
  totalSteps: number;
  onStepClick?: (step: FormStep) => void;
  completedSteps: Set<FormStep>;
}

export const StepIndicator = ({
  currentStep,
  totalSteps,
  onStepClick,
  completedSteps,
}: StepIndicatorProps) => {
  const handleStepClickInternal = React.useCallback(
    (e: React.MouseEvent<HTMLDivElement>) => {
      const stepAttr = e.currentTarget.dataset.step;
      if (stepAttr == null) return;
      const step = parseInt(stepAttr, 10) as FormStep;
      const isPast = step < currentStep;
      const canClick = (isPast || completedSteps.has(step)) && step !== currentStep;
      if (canClick && onStepClick) {
        onStepClick(step);
      }
    },
    [currentStep, completedSteps, onStepClick],
  );

  return (
    <div className="flex items-center justify-center space-x-2 mb-6">
      {Array.from({ length: totalSteps }, (_, i) => i as FormStep).map((step) => {
        const isCurrent = step === currentStep;
        const isCompleted = completedSteps.has(step) && !isCurrent; // Completed means PAST steps, not current
        const isPast = step < currentStep;
        const canClick = (isPast || completedSteps.has(step)) && !isCurrent;

        return (
          <React.Fragment key={step}>
            <div
              className={cn(
                'flex items-center space-x-2 transition-all',
                canClick && onStepClick && 'cursor-pointer hover:opacity-80',
                !canClick && 'cursor-default',
              )}
              onClick={handleStepClickInternal}
              data-step={step}
            >
              <div
                className={cn(
                  'flex items-center justify-center w-8 h-8 rounded-full border-2 transition-all',
                  // Priority order matters! Current takes precedence over everything
                  isCurrent
                    ? 'border-green-500 bg-green-500 text-white font-semibold shadow-md'
                    : isCompleted
                      ? 'border-green-500/60 bg-green-500/60 text-white'
                      : 'border-muted-foreground/30 bg-muted-foreground/5 text-muted-foreground',
                )}
              >
                {isCompleted ? (
                  <Check className="h-4 w-4" />
                ) : (
                  <span className="text-sm font-medium">{step + 1}</span>
                )}
              </div>
              <span
                className={cn(
                  'text-sm font-medium hidden sm:inline transition-colors',
                  isCurrent && 'text-green-600 font-semibold',
                  isCompleted && 'text-green-600/80',
                  !isCurrent && !isCompleted && 'text-muted-foreground',
                )}
              >
                {STEP_LABELS[step]}
              </span>
            </div>
            {step < totalSteps - 1 && (
              <div
                className={cn(
                  'h-0.5 w-12 transition-colors',
                  (isCompleted || isPast) && step < currentStep
                    ? 'bg-green-500/60'
                    : 'bg-muted-foreground/30',
                )}
              />
            )}
          </React.Fragment>
        );
      })}
    </div>
  );
};
