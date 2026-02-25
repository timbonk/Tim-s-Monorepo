'use client';

import { formatDate } from '@/app/(dashboard)/knowledge/utils';
import { AgentActionConfig } from '@/app/(dashboard)/agents/types';
import { Badge } from '@/components/ui/badge';
import { Clock } from 'lucide-react';
import * as React from 'react';
import { BodySmall } from '@/components/typography/brand';
import { cn } from '@/lib/utils';

interface ActionDetailsCardProps {
  action: AgentActionConfig;
}

export const ActionDetailsCard = ({ action }: ActionDetailsCardProps) => {
  return (
    <div className="p-4 space-y-6">
      <div className="flex items-start justify-between">
        <div className="space-y-4">
          {action.description && (
            <div className="space-y-1">
              <BodySmall>Description</BodySmall>
              <BodySmall className="text-sm text-secondary dark:text-neutral-400">
                {action.description}
              </BodySmall>
            </div>
          )}
          <div className="flex gap-6">
            <div className="flex flex-col space-y-2">
              <BodySmall>Endpoint</BodySmall>
              <BodySmall className="bg-background-secondary dark:bg-neutral-800 px-2 py-1 rounded">
                {action.url}
              </BodySmall>
            </div>
            <div className="flex flex-col space-y-2">
              <BodySmall>Method</BodySmall>
              <Badge
                variant="secondary"
                className="bg-background-secondary dark:bg-neutral-800 py-[5px] px-2"
              >
                {action.method}
              </Badge>
            </div>
            <div className="flex flex-col space-y-2">
              <BodySmall>LLM Access</BodySmall>
              <Badge
                variant="secondary"
                className={cn(
                  'py-[5px] px-2',
                  action.is_available_to_llm
                    ? 'bg-green-800/50'
                    : 'bg-background-secondary dark:bg-neutral-800',
                )}
              >
                {action.is_available_to_llm ? 'Available' : 'Not Available'}
              </Badge>
            </div>
          </div>

          <div className="flex gap-6">
            <div className="flex items-center gap-1">
              <Clock className="h-4 w-4 text-secondary" />
              <BodySmall isSecondary={true}>Updated {formatDate(action.updated_at)}</BodySmall>
            </div>
            {action.created_by && <div>Created by {action.created_by}</div>}
          </div>
        </div>
      </div>
    </div>
  );
};
