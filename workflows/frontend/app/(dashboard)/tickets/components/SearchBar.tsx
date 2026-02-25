'use client';

import { Icon } from '@/components/typography/brand';
import { Input } from '@/components/ui/input';
import { Search } from 'lucide-react';

interface SearchBarProps {
  value: string;
  onChange: (value: string) => void;
  onSearch: () => void;
  placeholder: string;
}

export const SearchBar = ({ value, onChange, onSearch, placeholder }: SearchBarProps) => {
  return (
    <div className="relative flex-1">
      <Icon
        className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-secondary"
        icon={<Search />}
      />
      <Input
        type="text"
        placeholder={placeholder}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="h-8 w-full pl-10 text-primary rounded-md border border-border/60 bg-transparent focus-visible:ring-0 placeholder:text-placeholder"
        onKeyDown={(e) => {
          if (e.key === 'Enter') {
            onSearch();
          }
        }}
      />
    </div>
  );
};
