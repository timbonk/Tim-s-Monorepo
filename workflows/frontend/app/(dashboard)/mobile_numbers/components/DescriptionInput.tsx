'use client';

import { Label } from '@/components/ui/label';

interface DescriptionInputProps {
  value: string;
  onChange: (value: string) => void;
}

export const DescriptionInput = ({ value, onChange }: DescriptionInputProps) => {
  return (
    <div className="space-y-2">
      <Label className="text-sm font-medium">Description (optional)</Label>
      <textarea
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder="Add a description for this phone number (e.g. specific use case, external experiment, etc.)"
        className="w-full min-h-[80px] px-3 py-2 text-sm border rounded-md resize-none focus:outline-none bg-background"
      />
    </div>
  );
};
