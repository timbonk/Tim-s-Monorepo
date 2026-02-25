'use client';

import { isDevModeAtom, selectedAgentAtom } from '@/jotai/agents';
import { ActionsOverview } from './actions/components/actions-overview';
import { KnowledgeOverview } from './knowledge-base/components/knowledge-overview';
import * as React from 'react';
import { useAtomValue } from 'jotai';
import { priorityOptionsList } from '@/lists/agents/priorityOptionsList';
import { priorityNumbersList } from '@/lists/agents/priorityNumbersList';
import { BodySmall } from '@/components/typography/brand';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { SystemPromptStatus } from '@/app/(dashboard)/agents/types';
import { useIsAgentLocked } from '@/app/(dashboard)/agents/hooks/useIsAgentLocked';

// Updated component using select dropdown instead of buttons
interface PriorityButtonsProps {
  priority: number;
  onChange: (value: number) => void;
}

export const PriorityButtons = ({ priority, onChange }: PriorityButtonsProps) => {
  return (
    <div className="flex items-center gap-2">
      <select
        value={priority}
        onChange={(e) => onChange(Number(e.target.value))}
        className="px-2 py-1 bg-background-secondary dark:bg-neutral-800 border border-border rounded-md text-sm text-primary dark:text-neutral-200 min-w-[170px]"
      >
        {priorityNumbersList.map((value) => (
          <option key={value} value={value}>
            {value} - {priorityOptionsList[value as keyof typeof priorityOptionsList]}
          </option>
        ))}
      </select>
    </div>
  );
};

// Add this new component for document selection
export const DocumentSelection = ({
  total,
  selected,
  onChange,
}: {
  total: number;
  selected: number;
  onChange: (value: number) => void;
}) => {
  const selectedAgent = useAtomValue(selectedAgentAtom);
  const isAgentDisabled = useIsAgentLocked(selectedAgent);

  const maxDocs = Math.min(10, total);
  const options = Array.from({ length: maxDocs + 1 }, (_, i) => i);

  return (
    <div className="space-y-1">
      <BodySmall isSecondary={isAgentDisabled}>
        How many documents can be used for responses?
      </BodySmall>
      <Select
        value={selected.toString()}
        onValueChange={(value) => onChange(Number(value))}
        disabled={isAgentDisabled}
      >
        <SelectTrigger className="rounded-full bg-background-secondary">
          <SelectValue placeholder="Select who speaks first" />
        </SelectTrigger>
        <SelectContent>
          {options.map((num) => (
            <SelectItem key={num} value={num.toString()}>
              {num === 0 ? 'No documents' : `${num} document${num > 1 ? 's' : ''}`}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </div>
  );
};

const ContentPage = () => {
  const isDevMode = useAtomValue(isDevModeAtom);

  return (
    <>
      <KnowledgeOverview />
      {isDevMode && <ActionsOverview />}
    </>
  );
};

export default ContentPage;
