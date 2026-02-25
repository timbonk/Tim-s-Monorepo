import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';

interface DescriptionInputProps {
  value: string;
  onChange: (value: string) => void;
}

export const DescriptionInput = ({ value, onChange }: DescriptionInputProps) => {
  return (
    <div className="space-y-2">
      <Label htmlFor="description" className="text-base">
        Description
      </Label>
      <Textarea
        id="description"
        placeholder="Enter a description for your knowledge base (optional)"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="min-h-[120px] resize-none"
      />
    </div>
  );
};
