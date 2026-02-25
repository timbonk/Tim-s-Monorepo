import React from 'react';
import { Label } from '@/components/ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { OrgConfigs } from '@/types/auth';
import { AGENT_NONE_VALUE } from '../constants';

interface AgentTemplateSelectorProps {
  value: string;
  onValueChange: (value: string) => void;
  availableAgents: OrgConfigs['agent_versions'];
  id?: string;
  label?: string;
}

export const AgentTemplateSelector: React.FC<AgentTemplateSelectorProps> = ({
  value,
  onValueChange,
  availableAgents,
  id = 'agent',
  label = 'Scope to Agent (Optional)',
}) => {
  if (!availableAgents || availableAgents.length === 0) {
    return null;
  }

  return (
    <div className="grid gap-2">
      <Label htmlFor={id}>{label}</Label>
      <Select value={value} onValueChange={onValueChange}>
        <SelectTrigger id={id}>
          <SelectValue placeholder="Select an agent" />
        </SelectTrigger>
        <SelectContent>
          <SelectItem value={AGENT_NONE_VALUE}>No agent filter</SelectItem>
          {availableAgents.map((agent) => (
            <SelectItem key={agent.agent_template_id} value={agent.agent_template_id}>
              {agent.agent_name}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
      {value === AGENT_NONE_VALUE ? (
        <p className="text-sm text-muted-foreground">
          Charts in this view will show data from all agents. You can filter by agent using the
          global filters above.
        </p>
      ) : (
        <p className="text-sm text-muted-foreground">
          All charts in this view will be filtered to show only data from the selected agent
          template (all versions).
        </p>
      )}
    </div>
  );
};
