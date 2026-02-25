import React, { useState } from 'react';
import { Button } from '@/components/ui/button';
import { ChevronDown, ChevronUp, X, Plus } from 'lucide-react';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import { AVAILABLE_JOURNEY_STEPS } from '../constants';

interface OrderedJourneyStepsDropdownProps {
  selectedSteps: string[];
  onStepsChange: (steps: string[]) => void;
  openDropdown: string | null;
  handleDropdownOpen: (dropdownId: string) => void;
  handleDropdownClose: () => void;
  loading?: boolean;
}

export const OrderedJourneyStepsDropdown = ({
  selectedSteps,
  onStepsChange,
  openDropdown,
  handleDropdownOpen,
  handleDropdownClose,
  loading = false,
}: OrderedJourneyStepsDropdownProps) => {
  const [isOpen, setIsOpen] = useState(false);
  const dropdownId = 'journey-steps-ordered';

  const handleToggle = () => {
    if (isOpen) {
      setIsOpen(false);
      handleDropdownClose();
    } else {
      setIsOpen(true);
      handleDropdownOpen(dropdownId);
    }
  };

  const handleStepToggle = (stepValue: string) => {
    if (selectedSteps.includes(stepValue)) {
      onStepsChange(selectedSteps.filter((step) => step !== stepValue));
    } else {
      onStepsChange([...selectedSteps, stepValue]);
    }
  };

  const moveStep = (fromIndex: number, toIndex: number) => {
    const newSteps = [...selectedSteps];
    const [movedStep] = newSteps.splice(fromIndex, 1);
    newSteps.splice(toIndex, 0, movedStep);
    onStepsChange(newSteps);
  };

  const removeStep = (stepValue: string) => {
    onStepsChange(selectedSteps.filter((step) => step !== stepValue));
  };

  const getStepLabel = (stepValue: string) => {
    return AVAILABLE_JOURNEY_STEPS.find((step) => step.value === stepValue)?.label || stepValue;
  };

  const availableSteps = AVAILABLE_JOURNEY_STEPS.filter(
    (step) => !selectedSteps.includes(step.value),
  );

  return (
    <div className="relative">
      <DropdownMenu open={isOpen} onOpenChange={setIsOpen}>
        <DropdownMenuTrigger asChild>
          <Button
            variant="outline"
            size="sm"
            className="w-auto justify-between h-8 px-3"
            onClick={handleToggle}
            disabled={loading}
          >
            <span className="text-sm font-medium">
              {selectedSteps.length === 0
                ? 'Journey Steps'
                : `${selectedSteps.length} step${selectedSteps.length !== 1 ? 's' : ''}`}
            </span>
            <ChevronDown className="h-4 w-4 ml-2 opacity-50" />
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent
          className="w-72 p-0"
          align="end"
          onCloseAutoFocus={(e) => e.preventDefault()}
        >
          {/* Header */}
          <div className="px-3 py-4 border-b bg-muted/30">
            <div className=" text-xs font-semibold">Journey Flow</div>
            <div className="text-xs text-muted-foreground mt-0.5">
              Configure the order of callers journey
            </div>
          </div>

          {/* Selected Steps */}
          {selectedSteps.length > 0 && (
            <div className="p-2 border-b">
              <div className="space-y-1.5">
                {selectedSteps.map((stepValue, index) => (
                  <div
                    key={stepValue}
                    className="flex items-center gap-2 p-1.5 bg-background border rounded-md hover:bg-muted/50 transition-colors"
                  >
                    <div className="flex items-center justify-center w-4 h-4 rounded-full bg-primary/10 text-primary text-xs font-medium">
                      {index + 1}
                    </div>
                    <span className="text-xs font-medium flex-1">{getStepLabel(stepValue)}</span>
                    <div className="flex items-center gap-0.5">
                      {index > 0 && (
                        <Button
                          variant="ghost"
                          size="sm"
                          className="h-5 w-5 p-0 hover:bg-muted"
                          onClick={() => moveStep(index, index - 1)}
                        >
                          <ChevronUp className="h-2.5 w-2.5" />
                        </Button>
                      )}
                      {index < selectedSteps.length - 1 && (
                        <Button
                          variant="ghost"
                          size="sm"
                          className="h-5 w-5 p-0 hover:bg-muted"
                          onClick={() => moveStep(index, index + 1)}
                        >
                          <ChevronDown className="h-2.5 w-2.5" />
                        </Button>
                      )}
                      <Button
                        variant="ghost"
                        size="sm"
                        className="h-5 w-5 p-0 text-muted-foreground hover:text-destructive hover:bg-destructive/10"
                        onClick={() => removeStep(stepValue)}
                      >
                        <X className="h-2.5 w-2.5" />
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Available Steps */}
          {availableSteps.length !== 0 && (
            <div className="px-4 py-2 mt-2">
              <div className="text-xs font-medium text-muted-foreground mb-1.5">Add Steps</div>
              <div className="space-y-0.5">
                {availableSteps.map((step) => (
                  <DropdownMenuItem
                    key={step.value}
                    onClick={(e) => {
                      e.preventDefault();
                      handleStepToggle(step.value);
                    }}
                    className="cursor-pointer flex items-center gap-2 px-2 py-1.5 rounded-md text-secondary hover:text-primary"
                  >
                    <Plus className="h-2.5 w-2.5" />
                    <span className="text-xs">{step.label}</span>
                  </DropdownMenuItem>
                ))}
              </div>
            </div>
          )}

          {/* Actions */}
          <div className="p-2 border-t bg-muted/20">
            <div className="flex gap-1.5">
              <Button
                variant="outline"
                size="sm"
                className="flex-1 h-7 text-xs"
                onClick={() => onStepsChange(AVAILABLE_JOURNEY_STEPS.map((s) => s.value))}
              >
                Select All
              </Button>
              <Button
                variant="outline"
                size="sm"
                className="flex-1 h-7 text-xs"
                onClick={() => onStepsChange([])}
              >
                Clear All
              </Button>
            </div>
          </div>
        </DropdownMenuContent>
      </DropdownMenu>
    </div>
  );
};
