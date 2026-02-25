'use client';

import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import {
  Command,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
} from '@/components/ui/command';
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover';
import { cn } from '@/lib/utils';
import { Filter, Check } from 'lucide-react';
import { useState } from 'react';

interface TagFilterProps {
  availableTags: string[];
  selectedTags: string[];
  onTagsChange: (tags: string[]) => void;
}

export const TagFilter = ({ availableTags, selectedTags, onTagsChange }: TagFilterProps) => {
  const [open, setOpen] = useState(false);

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <Button
          variant="outline"
          size="lg"
          className={cn(
            'border-muted-foreground/20 bg-background/50 hover:bg-muted/50 h-12 px-4 rounded-xl',
            selectedTags.length > 0 && 'text-primary',
          )}
        >
          <Filter className="mr-2 h-4 w-4" />
          {selectedTags.length > 0 ? (
            <div className="flex items-center gap-2">
              <span>Filter: {selectedTags.length} selected</span>
              <Button
                variant="ghost"
                size="sm"
                className="h-6 px-2 hover:bg-muted/50"
                onClick={(e) => {
                  e.stopPropagation();
                  onTagsChange([]);
                }}
              >
                Clear
              </Button>
            </div>
          ) : (
            'Filter tags'
          )}
        </Button>
      </PopoverTrigger>
      <PopoverContent
        className="w-80 p-0 bg-background/95 backdrop-blur-sm border-muted-foreground/10"
        align="start"
      >
        <Command>
          <CommandInput placeholder="Search tags..." className="border-none focus:ring-0 h-12" />
          <CommandEmpty>No tags found.</CommandEmpty>
          <CommandGroup className="max-h-[300px] overflow-auto p-2">
            {availableTags.map((tag) => (
              <CommandItem
                key={tag}
                onSelect={() => {
                  if (selectedTags.includes(tag)) {
                    onTagsChange(selectedTags.filter((t) => t !== tag));
                  } else {
                    onTagsChange([...selectedTags, tag]);
                  }
                }}
                className="flex items-center gap-2 px-3 py-2 rounded-lg cursor-pointer"
              >
                <div className="flex items-center justify-center w-5">
                  {selectedTags.includes(tag) && <Check className="h-4 w-4" />}
                </div>
                <Badge
                  variant="secondary"
                  className={cn(
                    'px-3 py-1 text-sm font-light bg-muted-foreground/10 hover:bg-muted-foreground/20 transition-colors',
                    selectedTags.includes(tag) && 'bg-primary/20 hover:bg-primary/30',
                  )}
                >
                  {tag}
                </Badge>
              </CommandItem>
            ))}
          </CommandGroup>
        </Command>
      </PopoverContent>
    </Popover>
  );
};
