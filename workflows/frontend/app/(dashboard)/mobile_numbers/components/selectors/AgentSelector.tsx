import { AgentTemplate } from '@/app/(dashboard)/agents/types';
import { Label } from '@/components/ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { ScrollArea } from '@/components/ui/scroll-area';
import { BodySmall } from '@/components/typography/brand';

interface AgentSelectorProps {
  agents: AgentTemplate[];
  selectedAgent?: AgentTemplate;
  onSelect: (agent: AgentTemplate) => void;
  label?: string;
  description?: string;
  emptyMessage?: string;
}

export const AgentSelector = ({
  agents,
  selectedAgent,
  onSelect,
  label = 'Voice Agent',
  description = 'Phone numbers can only be attached to live voice agents',
  emptyMessage = 'No available voice agents. Either create a new voice agent or free up an existing one.',
}: AgentSelectorProps) => {
  if (agents && agents?.length === 0) {
    return (
      <div className="rounded-lg border p-4 bg-muted/50">
        <BodySmall isSecondary={true}>{emptyMessage}</BodySmall>
      </div>
    );
  }

  return (
    <div className="space-y-2">
      <div className="flex flex-col gap-1">
        <Label className="text-sm font-medium">{label}</Label>
        {description && <BodySmall isSecondary={true}>{description}</BodySmall>}
      </div>
      <Select
        value={selectedAgent?.id}
        onValueChange={(value) => {
          const agent = agents.find((a) => a.id === value);
          if (agent) onSelect(agent);
        }}
      >
        <SelectTrigger className="h-11">
          <SelectValue placeholder="Select an agent" />
        </SelectTrigger>
        <SelectContent className="max-h-64">
          <ScrollArea className="h-full">
            {agents.map((agent) => (
              <SelectItem key={agent.id} value={agent.id} className="py-3">
                {agent.name}
              </SelectItem>
            ))}
          </ScrollArea>
        </SelectContent>
      </Select>
    </div>
  );
};
