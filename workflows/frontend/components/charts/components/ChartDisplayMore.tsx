import { Eye, EyeOff } from 'lucide-react';
import React from 'react';

interface ChartDisplayMoreProps {
  showAll: boolean;
  onToggle: (value: boolean) => void;
}

export const ChartDisplayMore = ({ showAll, onToggle }: ChartDisplayMoreProps) => {
  return (
    <button
      onClick={() => onToggle(!showAll)}
      className="flex items-center gap-1 px-3 py-1 rounded-md text-sm text-secondary hover:bg-hover transition-all"
    >
      {showAll ? (
        <>
          <EyeOff size={16} /> Hide
        </>
      ) : (
        <>
          <Eye size={16} /> Show all
        </>
      )}
    </button>
  );
};
