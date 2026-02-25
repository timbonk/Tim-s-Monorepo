import { Label } from '@/components/ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { ScrollArea } from '@/components/ui/scroll-area';
import { useEffect } from 'react';

interface PhoneNumberSelectorProps {
  selectedPhoneNumber?: string;
  availableNumbers: string[];
  isLoading: boolean;
  onSelect: (number: string) => void;
  formatPhoneNumber: (number: string) => string;
}

export const PhoneNumberSelector = ({
  selectedPhoneNumber,
  availableNumbers,
  isLoading,
  onSelect,
  formatPhoneNumber,
}: PhoneNumberSelectorProps) => {
  return (
    <div className="space-y-2">
      <Label className="text-sm font-medium">Phone number</Label>
      <Select value={selectedPhoneNumber} onValueChange={onSelect} disabled={isLoading}>
        <SelectTrigger className="h-11" disabled={availableNumbers?.length === 0}>
          <SelectValue defaultValue={selectedPhoneNumber} placeholder={'Select a phone number'}>
            {selectedPhoneNumber ? formatPhoneNumber(selectedPhoneNumber) : 'Select a phone number'}
          </SelectValue>
        </SelectTrigger>
        <SelectContent className="max-h-64">
          <ScrollArea className="h-full">
            {availableNumbers.map((number) => (
              <SelectItem key={number} value={number} className="py-3">
                {formatPhoneNumber(number)}
              </SelectItem>
            ))}
          </ScrollArea>
        </SelectContent>
      </Select>
      {!isLoading && availableNumbers.length === 0 && (
        <p className="text-sm text-muted-foreground mt-2">
          No phone numbers available for the selected region
        </p>
      )}
    </div>
  );
};
