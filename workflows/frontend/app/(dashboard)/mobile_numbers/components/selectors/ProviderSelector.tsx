import { Label } from '@/components/ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { Providers } from '../../types';
import { BodySmall } from '@/components/typography/brand';

interface ProviderSelectorProps {
  selectedProvider?: Providers;
  onSelect: (provider: Providers) => void;
}

export const ProviderSelector = ({ selectedProvider, onSelect }: ProviderSelectorProps) => {
  return (
    <div className="space-y-2">
      <div className="flex flex-col gap-1">
        <Label className="text-sm font-medium">Provider</Label>
        <BodySmall isSecondary={true}>Select the phone number provider</BodySmall>
      </div>
      <Select value={selectedProvider} onValueChange={(value) => onSelect(value as Providers)}>
        <SelectTrigger className="h-11">
          <SelectValue placeholder="Select a provider" />
        </SelectTrigger>
        <SelectContent>
          <SelectItem value={Providers.TWILIO} className="py-3">
            Twilio
          </SelectItem>
          <SelectItem value={Providers.TELNYX} className="py-3">
            Telnyx
          </SelectItem>
        </SelectContent>
      </Select>
    </div>
  );
};
