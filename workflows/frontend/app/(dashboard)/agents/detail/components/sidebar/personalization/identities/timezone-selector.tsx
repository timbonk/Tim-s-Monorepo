import { BodySmall } from '@/components/typography/brand';
import {
  Select,
  SelectContent,
  SelectGroup,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { Input } from '@/components/ui/input';
import { useState } from 'react';
import { useTimezoneSelect, allTimezones } from 'react-timezone-select';
import { ScrollArea } from '@/components/ui/scroll-area';
import { useAtomValue } from 'jotai';
import { selectedAgentAtom } from '@/jotai/agents';
import { useIsAgentLocked } from '@/app/(dashboard)/agents/hooks/useIsAgentLocked';

interface TimezoneSelectorProps {
  value: string;
  onChange: (value: string) => void;
}

export const TimezoneSelector = ({ value, onChange }: TimezoneSelectorProps) => {
  const [searchQuery, setSearchQuery] = useState('');
  const selectedAgent = useAtomValue(selectedAgentAtom);
  const isAgentDisabled = useIsAgentLocked(selectedAgent);

  const labelStyle = 'original'; // Used in react-timezone-select package to style the timezone labels
  const { options } = useTimezoneSelect({ labelStyle, ...allTimezones });

  const handleSelectChange = (selectedValue: string) => {
    onChange(selectedValue);
  };

  // Find the currently selected option
  const selectedOption = options.find((option) => option.value === value);

  // Filter options based on search query
  const filteredOptions = options.filter((option) =>
    option.label.toLowerCase().includes(searchQuery.toLowerCase()),
  );

  // Always include the selected option in the filtered list if it exists and isn't already included
  const displayOptions =
    selectedOption && !filteredOptions.some((option) => option.value === value)
      ? [selectedOption, ...filteredOptions]
      : filteredOptions;

  return (
    <div className="space-y-1 w-full">
      <BodySmall isSecondary={isAgentDisabled}>Timezone</BodySmall>

      <Select value={value} onValueChange={handleSelectChange}>
        <SelectTrigger className="rounded-full bg-background-secondary" disabled={isAgentDisabled}>
          <SelectValue placeholder="Select timezone" />
        </SelectTrigger>
        <SelectContent>
          <div className="px-2 py-2">
            <Input
              placeholder="Search timezone..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="mb-2"
              disabled={isAgentDisabled}
            />
          </div>
          <ScrollArea className="h-[300px]">
            <SelectGroup>
              {displayOptions.length === 0 ? (
                <div className="px-2 py-2 text-sm text-muted-foreground">No results found</div>
              ) : (
                displayOptions.map((tz) => (
                  <SelectItem key={tz.value} value={tz.value}>
                    {tz.label}
                  </SelectItem>
                ))
              )}
            </SelectGroup>
          </ScrollArea>
        </SelectContent>
      </Select>

      <p className="text-xs text-secondary mt-1">Format: Region/City (e.g., America/Los_Angeles)</p>
    </div>
  );
};
