import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';

interface NameInputProps {
  value: string;
  onChange: (value: string) => void;
}

export const NameInput = ({ value, onChange }: NameInputProps) => {
  return (
    <div className="space-y-2">
      <Label htmlFor="name" className="text-base">
        Name
      </Label>
      <Input
        id="name"
        placeholder="Enter knowledge base name"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="h-12"
        required
      />
    </div>
  );
};
