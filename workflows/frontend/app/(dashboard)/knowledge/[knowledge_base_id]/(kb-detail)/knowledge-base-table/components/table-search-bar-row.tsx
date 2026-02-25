import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from '@/components/ui/alert-dialog';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import useIsMemberRole from '@/hooks/auth/useIsMemberRole';
import { Search } from 'lucide-react';

interface SearchBarProps {
  searchTerm: string;
  availableTags: string[];
  selectedTags: string[];
  onSearch: (e: React.ChangeEvent<HTMLInputElement>) => void;
  onTagsChange: (tags: string[]) => void;
  selectedDocIds: string[];
  onDeleteSelected: () => void;
}

interface SearchInputProps {
  searchTerm: string;
  onSearch: (e: React.ChangeEvent<HTMLInputElement>) => void;
}

const SearchInput = ({ searchTerm, onSearch }: SearchInputProps) => {
  const searchText = 'Search document by title, source, or content...';

  return (
    <div className="relative flex-1">
      <Search className="absolute left-4 top-1/2 h-5 w-5 -translate-y-1/2 text-muted-foreground/60" />
      <Input
        placeholder={searchText}
        value={searchTerm}
        onChange={onSearch}
        className="pl-12 h-12 w-full max-w-xl bg-background/50 border-muted-foreground/20 rounded-xl"
      />
    </div>
  );
};

export const SearchBarRow = ({
  searchTerm,
  onSearch,
  selectedDocIds,
  onDeleteSelected,
}: SearchBarProps) => {
  return (
    <div className="flex items-center justify-between gap-4 flex-1">
      {/* Search Toggle and Input */}
      <div className="relative flex justify-start items-center w-full max-w-[750px] gap-4 pl-1">
        <SearchInput searchTerm={searchTerm} onSearch={onSearch} />
      </div>

      {/* Delete Button */}
      <div className="flex items-center gap-3">
        {selectedDocIds.length > 0 && (
          <OptionalDeleteButton
            handleDeleteSelected={onDeleteSelected}
            selectedDocIds={selectedDocIds}
          />
        )}
      </div>
    </div>
  );
};

const OptionalDeleteButton = ({
  handleDeleteSelected,
  selectedDocIds,
}: {
  handleDeleteSelected: () => void;
  selectedDocIds: string[];
}) => {
  const isMember = useIsMemberRole();

  return (
    <AlertDialog>
      <AlertDialogTrigger asChild>
        <Button variant="destructive" disabled={isMember}>
          Delete selected ({selectedDocIds.length})
        </Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>Are you sure?</AlertDialogTitle>
          <AlertDialogDescription>
            This will permanently delete {selectedDocIds.length} selected document
            {selectedDocIds.length === 1 ? '' : 's'}. This action cannot be undone.
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel>Cancel</AlertDialogCancel>
          <AlertDialogAction onClick={handleDeleteSelected}>
            Delete {selectedDocIds.length} document
            {selectedDocIds.length === 1 ? '' : 's'}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
};
