'use client';

import React from 'react';
import { Users, FileText, Play } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
import { CustomFieldAttachmentInfo, CustomFieldScope } from '../types';
import { sortAttachmentsByHierarchy, getScopeDisplayInfo } from '../utils/scopeUtils';

interface ScopeIndicatorsProps {
  attachments?: CustomFieldAttachmentInfo[];
  maxDisplay?: number;
}

const getScopeIcon = (scope: CustomFieldScope) => {
  switch (scope) {
    case CustomFieldScope.TEAM:
      return Users;
    case CustomFieldScope.TEMPLATE:
      return FileText;
    case CustomFieldScope.AGENT:
      return Play;
    default:
      return Users;
  }
};

const getScopeColors = (scope: CustomFieldScope) => {
  switch (scope) {
    case CustomFieldScope.TEAM:
      return 'bg-green-500/5 text-green-400 border-green-500/20';
    case CustomFieldScope.TEMPLATE:
      return 'bg-orange-500/5 text-orange-400 border-orange-500/20';
    case CustomFieldScope.AGENT:
      return 'bg-cyan-500/5 text-cyan-400 border-cyan-500/20';
    default:
      return 'bg-muted-foreground/5 text-muted-foreground border-muted-foreground/20';
  }
};

/**
 * Component to render scope indicators for custom fields
 * Shows enabled attachment scopes with icons and colors
 */
export const ScopeIndicators = ({ attachments, maxDisplay = 3 }: ScopeIndicatorsProps) => {
  if (!attachments?.length) {
    return (
      <div className="flex">
        <span className="text-xs leading-4 text-primary">No scopes</span>
      </div>
    );
  }

  const enabledAttachments = attachments.filter((att) => att.enabled);

  if (enabledAttachments.length === 0) {
    return (
      <div className="flex">
        <span className="text-xs leading-4 text-primary">All disabled</span>
      </div>
    );
  }

  const sortedAttachments = sortAttachmentsByHierarchy(enabledAttachments);

  return (
    <TooltipProvider>
      <div className="flex flex-wrap gap-1">
        {sortedAttachments.slice(0, maxDisplay).map((att, idx) => {
          const Icon = getScopeIcon(att.scope);
          const colors = getScopeColors(att.scope);
          const displayInfo = getScopeDisplayInfo(att);

          const badge = (
            <Badge
              variant="outline"
              className={`text-xs px-2 py-0.5 flex items-center gap-1 font-light ${colors}`}
            >
              <Icon className="h-3 w-3" />
              <span>{displayInfo.label}</span>
            </Badge>
          );

          // Only wrap with tooltip if sublabel exists
          if (displayInfo.sublabel) {
            return (
              <Tooltip key={att.attachment_id || `${att.scope}-${idx}`}>
                <TooltipTrigger asChild>
                  <span className="inline-block">{badge}</span>
                </TooltipTrigger>
                <TooltipContent side="top" className="px-3 py-1.5">
                  {displayInfo.sublabel}
                </TooltipContent>
              </Tooltip>
            );
          }

          return (
            <span key={att.attachment_id || `${att.scope}-${idx}`} className="inline-block">
              {badge}
            </span>
          );
        })}
        {enabledAttachments.length > maxDisplay && (
          <Badge
            variant="outline"
            className="text-xs px-2 py-0.5 bg-muted-foreground/10 text-muted-foreground"
          >
            +{enabledAttachments.length - maxDisplay}
          </Badge>
        )}
      </div>
    </TooltipProvider>
  );
};
