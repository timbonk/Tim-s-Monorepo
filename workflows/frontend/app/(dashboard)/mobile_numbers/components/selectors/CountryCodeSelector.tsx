import { Button } from '@/components/ui/button';
import {
  Command,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
} from '@/components/ui/command';
import { Label } from '@/components/ui/label';
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover';
import { ScrollArea } from '@/components/ui/scroll-area';
import { cn } from '@/lib/utils';
import { Check, ChevronsUpDown } from 'lucide-react';
import { useState } from 'react';
import { COUNTRY_CODES } from '../../constants';
import { CountryCodes, Providers } from '../../types';

interface CountryCodeSelectorProps {
  selectedCountryCode?: CountryCodes;
  onSelect: (code: CountryCodes) => void;
  provider: Providers;
}

export const CountryCodeSelector = ({
  selectedCountryCode,
  onSelect,
  provider,
}: CountryCodeSelectorProps) => {
  const [isOpen, setIsOpen] = useState(false);

  return (
    <div className="space-y-2">
      <Label className="text-sm font-medium">Country code</Label>
      <Popover open={isOpen} onOpenChange={setIsOpen}>
        <PopoverTrigger asChild>
          <Button
            variant="outline"
            role="combobox"
            aria-expanded={isOpen}
            className="w-full justify-between h-11"
            disabled={provider === Providers.TELNYX}
          >
            {selectedCountryCode
              ? COUNTRY_CODES.find((country) => country.code === selectedCountryCode)?.name
              : 'Select country code...'}
            <ChevronsUpDown className="ml-2 h-4 w-4 shrink-0 opacity-50" />
          </Button>
        </PopoverTrigger>
        <PopoverContent className="w-[var(--radix-popover-trigger-width)] p-0 bg-background border shadow-md">
          <Command>
            <CommandInput placeholder="Search country..." />
            <CommandEmpty>No country found.</CommandEmpty>
            <CommandGroup>
              <ScrollArea className="max-h-64">
                {COUNTRY_CODES.map((country) => (
                  <CommandItem
                    key={country.code}
                    className="pl-0"
                    value={country.name}
                    onSelect={() => {
                      onSelect(country.code);
                      setIsOpen(false);
                    }}
                  >
                    <Check
                      className={cn(
                        'mr-2 h-4 w-4',
                        selectedCountryCode === country.code ? 'opacity-100' : 'opacity-0',
                      )}
                    />
                    {country.name} ({country.code})
                  </CommandItem>
                ))}
              </ScrollArea>
            </CommandGroup>
          </Command>
        </PopoverContent>
      </Popover>
    </div>
  );
};
