import React, { useState } from 'react';
import { Button } from '@/components/ui/button';
import { Plus, PencilIcon, Wrench } from 'lucide-react';
import { cn } from '@/lib/utils';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';

interface ExpandableActionButtonProps {
  onEdit: () => void;
  onCreate: () => void;
  isVisible: boolean;
  isEditMode?: boolean;
}

const ExpandableActionButton: React.FC<ExpandableActionButtonProps> = ({
  onEdit,
  onCreate,
  isVisible,
  isEditMode = false,
}) => {
  const [isExpanded, setIsExpanded] = useState(false);

  if (!isVisible) {
    return null;
  }

  return (
    <div
      className="relative group"
      onMouseEnter={() => setIsExpanded(true)}
      onMouseLeave={() => setIsExpanded(false)}
    >
      {/* Invisible trigger area - positioned to the right */}
      <div className="absolute inset-0 w-8 h-8 -right-4 -top-4" />

      {/* Pillbox container */}
      <div
        className={cn(
          'flex items-center bg-background-secondary dark:bg-slate-800 border border-border dark:border-slate-600 shadow-sm transition-all duration-500 ease-out overflow-hidden h-8',
          isExpanded ? 'w-auto rounded-full opacity-100' : 'w-8 rounded-full opacity-90',
        )}
      >
        {/* Collapsed state - show a small circle */}
        {!isExpanded && (
          <Button
            size="icon"
            className="h-8 w-8 rounded-full p-0 hover:bg-hover dark:hover:bg-slate-700 transition-colors bg-background-secondary dark:bg-slate-800 border-0"
          >
            <Wrench className="h-4 w-4 text-primary dark:text-slate-200" />
          </Button>
        )}

        {/* Expanded state - show Edit and Create */}
        {isExpanded && (
          <>
            <Button
              variant="ghost"
              size="sm"
              onClick={onEdit}
              className="h-8 px-3 text-xs hover:bg-hover dark:hover:bg-slate-700 transition-colors rounded-full whitespace-nowrap text-primary dark:text-slate-200 bg-background-secondary dark:bg-slate-800 border-0"
            >
              <PencilIcon className="h-3 w-3 mr-1" />
              Edit
            </Button>
            <div className="w-px h-6 bg-border dark:bg-slate-600 mx-1" />
            <Button
              variant="ghost"
              size="sm"
              onClick={onCreate}
              className="h-8 px-3 text-xs hover:bg-hover dark:hover:bg-slate-700 transition-colors rounded-full whitespace-nowrap text-primary dark:text-slate-200 bg-background-secondary dark:bg-slate-800 border-0"
            >
              <Plus className="h-3 w-3 mr-1" />
              Create
            </Button>
          </>
        )}
      </div>

      {/* Tooltip */}
      <TooltipProvider>
        <Tooltip>
          <TooltipTrigger asChild>
            <div className="absolute inset-0 pointer-events-none" />
          </TooltipTrigger>
          <TooltipContent>
            <p>Dashboard actions</p>
          </TooltipContent>
        </Tooltip>
      </TooltipProvider>
    </div>
  );
};

export default ExpandableActionButton;
