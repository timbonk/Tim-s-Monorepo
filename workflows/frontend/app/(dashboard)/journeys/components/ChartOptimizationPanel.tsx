import React, { useState } from 'react';
import { Button } from '@/components/ui/button';
import { ChevronDown } from 'lucide-react';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';

interface ChartOptimizationPanelProps {
  volumeThreshold: number;
  topNPerLevel: number;
  onVolumeThresholdChange: (value: number) => void;
  onTopNPerLevelChange: (value: number) => void;
}

export const ChartOptimizationPanel = ({
  volumeThreshold,
  topNPerLevel,
  onVolumeThresholdChange,
  onTopNPerLevelChange,
}: ChartOptimizationPanelProps) => {
  const [isOpen, setIsOpen] = useState(false);

  return (
    <DropdownMenu open={isOpen} onOpenChange={setIsOpen}>
      <DropdownMenuTrigger asChild>
        <Button variant="outline" size="sm" className="w-auto justify-between h-8 px-3">
          <span className="text-sm font-medium">
            Levels (≥{volumeThreshold} tickets, {topNPerLevel} nodes)
          </span>
          <ChevronDown className="h-4 w-4 ml-2 opacity-50" />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent
        className="w-80 p-4"
        align="end"
        onCloseAutoFocus={(e) => e.preventDefault()}
      >
        {/* Header */}
        <div className="mb-4">
          <div className="text-sm font-semibold text-secondary">Chart optimization</div>
          <div className="text-xs text-secondary mt-0.5">Adjust chart display settings</div>
        </div>

        {/* Volume Threshold */}
        <div className="mb-4">
          <label className="block text-xs font-medium mb-2">
            Volume Threshold (≥{volumeThreshold} tickets)
          </label>
          <input
            type="range"
            min="0"
            max="1000"
            step="10"
            value={volumeThreshold}
            onChange={(e) => onVolumeThresholdChange(Number(e.target.value))}
            className="w-full h-2 bg-gray-200 rounded-lg appearance-none cursor-pointer"
          />
          <div className="text-xs text-secondary mt-1">Filter out low-volume nodes</div>
        </div>

        {/* Max Nodes Per Level */}
        <div>
          <label className="block text-xs font-medium mb-2">
            Max nodes per level: {topNPerLevel}
          </label>
          <input
            type="range"
            min="5"
            max="100"
            step="1"
            value={topNPerLevel}
            onChange={(e) => onTopNPerLevelChange(Number(e.target.value))}
            className="w-full h-2 bg-gray-200 rounded-lg appearance-none cursor-pointer"
          />
          <div className="text-xs text-secondary mt-1">Show only top nodes per level</div>
        </div>
      </DropdownMenuContent>
    </DropdownMenu>
  );
};
