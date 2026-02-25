import { AgentTemplate } from '../types';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { ScrollArea } from '@/components/ui/scroll-area';
import { Body, BodySmall } from '@/components/typography/brand';

interface AgentSelectorProps {
  agents: AgentTemplate[];
  selectedAgentId?: string;
  onAgentSelect: (agentId: string) => void;
  disabled?: boolean;
}

export const AgentSelector = ({
  agents,
  selectedAgentId,
  onAgentSelect,
  disabled,
}: AgentSelectorProps) => {
  if (agents && agents?.length === 0) {
    return (
      <div className="rounded-lg border p-4 bg-background-secondary">
        <BodySmall>Create a voice agents to start adding custom fields.</BodySmall>
      </div>
    );
  }

  return (
    <div>
      <div className="flex flex-col">
        <Body>Agent</Body>
        <BodySmall isSecondary={true} className="mb-2">
          Select an agent to associate with this custom field
        </BodySmall>
      </div>
      <Select value={selectedAgentId} onValueChange={onAgentSelect} disabled={disabled}>
        <SelectTrigger className="bg-background-secondary">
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
