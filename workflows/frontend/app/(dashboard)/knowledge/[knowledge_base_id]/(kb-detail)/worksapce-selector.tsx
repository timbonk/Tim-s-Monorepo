import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
  DialogFooter,
} from '@/components/ui/dialog';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { InfoIcon, Database, X } from 'lucide-react';
import { toast } from 'sonner';

export type WorkspaceSource = 'zendesk';

interface WorkspaceSelectorProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSourceSelect: (source: WorkspaceSource | undefined) => void;
  selectedSource?: WorkspaceSource;
}

const workspaceOptions: { value: WorkspaceSource; label: string }[] = [
  { value: 'zendesk', label: 'Zendesk' },
];

const WorkspaceSelector = ({
  open,
  onOpenChange,
  onSourceSelect,
  selectedSource,
}: WorkspaceSelectorProps) => {
  const handleSourceSelect = (value: WorkspaceSource) => {
    onSourceSelect(value);
    onOpenChange(false);
    toast.success('Workspace Updated', {
      description: `Successfully connected to ${workspaceOptions.find((opt) => opt.value === value)?.label}`,
    });
  };

  const clearSelection = () => {
    onSourceSelect(undefined);
    toast.success('Workspace Removed', {
      description: 'Successfully removed workspace connection',
    });
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogTrigger asChild>
        <Button variant="outline" size="lg" className="gap-2 pr-3">
          <Database className="h-4 w-4" />
          <span className="truncate">
            {selectedSource
              ? workspaceOptions.find((opt) => opt.value === selectedSource)?.label
              : 'Sync workspace'}
          </span>
          {selectedSource && (
            <X
              className="h-4 w-4 ml-2 opacity-60 hover:opacity-100"
              onClick={(e) => {
                e.stopPropagation();
                clearSelection();
              }}
            />
          )}
        </Button>
      </DialogTrigger>
      <DialogContent className="sm:max-w-[500px]">
        <DialogHeader className="space-y-4">
          <DialogTitle className="text-xl font-semibold">Select workspace source</DialogTitle>
          <p className="text-muted-foreground leading-relaxed">
            Data from your selected workspace will be refreshed every 24 hours to ensure your
            knowledge base stays up to date.
          </p>
        </DialogHeader>
        <div className="py-6">
          <Select value={selectedSource} onValueChange={handleSourceSelect}>
            <SelectTrigger className="h-12 text-base">
              <SelectValue placeholder="Select a workspace source" />
            </SelectTrigger>
            <SelectContent>
              {workspaceOptions.map((option) => (
                <SelectItem key={option.value} value={option.value} className="text-base py-3">
                  {option.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            Cancel
          </Button>
          {selectedSource && (
            <Button
              variant="ghost"
              onClick={clearSelection}
              className="text-red-600 hover:text-red-700 hover:bg-red-50"
            >
              Remove Connection
            </Button>
          )}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export default WorkspaceSelector;
