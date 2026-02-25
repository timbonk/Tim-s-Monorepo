import { Label } from '@/components/ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { ScrollArea } from '@/components/ui/scroll-area';
import { AgentVersionResponse } from '@/app/(dashboard)/agents/types';
import { BodySmall } from '@/components/typography/brand';

export type VersionSelectionMode = 'live' | 'version';

interface VersionSelectorProps {
  versions: AgentVersionResponse[];
  selectedMode: VersionSelectionMode;
  selectedVersionId?: string;
  onSelect: (mode: VersionSelectionMode, versionId?: string) => void;
  disabled?: boolean;
}

export const VersionSelector = ({
  versions,
  selectedMode,
  selectedVersionId,
  onSelect,
  disabled,
}: VersionSelectorProps) => {
  const labelFor = (v: AgentVersionResponse) => {
    const flag = v.is_live ? ' (live)' : v.version == null ? ' (draft)' : '';
    return v.version == null ? `Draft${flag}` : `Version ${v.version}${flag}`;
  };

  const combinedOptions: { label: string; value: string }[] = [
    { label: 'Follow live version', value: '__live__' },
    ...versions.map((v) => ({ label: labelFor(v), value: v.id })),
  ];

  const currentValue = selectedMode === 'live' ? '__live__' : selectedVersionId || '';

  return (
    <div className="space-y-2">
      <div className="flex flex-col gap-1">
        <Label className="text-sm font-medium">Agent Version</Label>
        <BodySmall isSecondary={true}>
          Choose a specific version to pin, or follow the live version.
        </BodySmall>
      </div>
      <Select
        value={currentValue}
        onValueChange={(value) => {
          if (value === '__live__') {
            onSelect('live');
          } else {
            onSelect('version', value);
          }
        }}
        disabled={disabled}
      >
        <SelectTrigger className="h-11">
          <SelectValue placeholder="Select version" />
        </SelectTrigger>
        <SelectContent className="max-h-64">
          <ScrollArea className="h-full">
            {combinedOptions.map((opt) => (
              <SelectItem key={opt.value} value={opt.value} className="py-3">
                {opt.label}
              </SelectItem>
            ))}
          </ScrollArea>
        </SelectContent>
      </Select>
    </div>
  );
};
