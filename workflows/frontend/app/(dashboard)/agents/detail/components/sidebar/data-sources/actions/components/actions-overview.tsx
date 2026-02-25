'use client';

import { ActionDetailsCard } from './action-details-card';
import { AttachActionsModal } from './attach-actions-modal';
import { AgentType } from '@/app/(dashboard)/agents/types';
import { APIMethodChip } from '@/components/chips/APIMethodChip';
import { TextContainer } from '@/components/containers/TextContainer';
import { Body, Heading5 } from '@/components/typography/brand';
import { Badge } from '@/components/ui/badge';
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '@/components/ui/collapsible';
import { selectedAgentAtom } from '@/jotai/agents';
import { useAtomValue } from 'jotai';
import { ChevronDown, ChevronRight, Info, Clock } from 'lucide-react';
import * as React from 'react';
import { getDefaultActions } from '@/app/(dashboard)/agents/utils/getAvailableActions';
import { BodySmall } from '@/components/typography/brand';
import { cn } from '@/lib/utils';

const EmptyActionView = () => {
  return (
    <div className="flex flex-col items-center justify-center p-8 text-center space-y-3 bg-background-secondary dark:bg-neutral-800/30 rounded-lg border border-border">
      <Info className="h-8 w-8 text-secondary dark:text-neutral-400" />
      <div>
        <h3 className="font-medium mb-1">No actions attached</h3>
        <p className="text-sm text-secondary dark:text-neutral-400 mb-4">
          Attach actions to enable your AI assistant to perform API requests
        </p>
        <AttachActionsModal />
      </div>
    </div>
  );
};

export const ActionsOverview = () => {
  const selectedAgent = useAtomValue(selectedAgentAtom);
  const [expandedAction, setExpandedAction] = React.useState<string | null>(null);
  const defaultActions = getDefaultActions(selectedAgent);

  if (!selectedAgent || selectedAgent.agent_type === AgentType.REASONING) return null;

  const totalActions =
    (selectedAgent?.actions?.length || 0) + (selectedAgent?.reasoning_actions?.length || 0);

  return (
    <TextContainer variant="heading-5" isForm={true}>
      <Heading5
        subheader={`${totalActions} attached API${totalActions > 1 ? 's' : ''}`}
        isBorder={true}
      >
        APIs
      </Heading5>
      <div className="space-y-3">
        {Boolean(totalActions) && (
          <div className="flex justify-between items-center">
            <h4 className="text-sm font-medium">Attached APIs</h4>
            <AttachActionsModal />
          </div>
        )}

        <div className="space-y-2">
          {totalActions ? (
            <>
              {/* Regular Actions */}
              {selectedAgent?.actions.map((action) => (
                <Collapsible
                  key={action.id}
                  open={expandedAction === action.id}
                  onOpenChange={() =>
                    setExpandedAction(expandedAction === action.id ? null : action.id)
                  }
                >
                  <div className="rounded-lg bg-background-secondary dark:bg-neutral-800/30 border border-border overflow-hidden">
                    <CollapsibleTrigger className="w-full">
                      <div className="flex items-center justify-between p-1.5">
                        <div className="flex items-center gap-3">
                          <div className="text-sm">{action.name}</div>
                          <APIMethodChip method={action.method} />
                        </div>
                        <div className="flex items-center gap-3">
                          <Badge
                            variant="secondary"
                            className={
                              action.is_available_to_llm
                                ? 'bg-green-700/50 text-green-400'
                                : 'bg-background-secondary dark:bg-neutral-700/50 text-secondary'
                            }
                          >
                            {action.is_available_to_llm ? 'LLM Available' : 'Via Codeblock'}
                          </Badge>
                          {expandedAction === action.id ? (
                            <ChevronDown className="h-5 w-5" />
                          ) : (
                            <ChevronRight className="h-5 w-5" />
                          )}
                        </div>
                      </div>
                    </CollapsibleTrigger>
                    <CollapsibleContent>
                      <div className="border-t border-border">
                        <ActionDetailsCard action={action} />
                      </div>
                    </CollapsibleContent>
                  </div>
                </Collapsible>
              ))}

              {/* Reasoning Agents */}
              {selectedAgent?.reasoning_actions?.map((agent) => (
                <Collapsible
                  key={agent.id}
                  open={expandedAction === agent.id}
                  onOpenChange={() =>
                    setExpandedAction(expandedAction === agent.id ? null : agent.id)
                  }
                >
                  <div className="rounded-lg bg-background-secondary dark:bg-neutral-800/30 border border-border overflow-hidden">
                    <CollapsibleTrigger className="w-full">
                      <div className="flex items-center justify-between p-1.5">
                        <div className="flex items-center gap-3">
                          <div className="text-sm">{agent.name}</div>
                          <APIMethodChip method="POST" />
                        </div>
                        <div className="flex items-center gap-3">
                          <Badge variant="secondary" className="bg-purple-600/20 text-purple-400">
                            Reasoning Agent
                          </Badge>
                          {expandedAction === agent.id ? (
                            <ChevronDown className="h-5 w-5" />
                          ) : (
                            <ChevronRight className="h-5 w-5" />
                          )}
                        </div>
                      </div>
                    </CollapsibleTrigger>
                    <CollapsibleContent>
                      <div className="border-t border-border p-4">
                        <div className="space-y-2">
                          <div>
                            <h4 className="text-sm font-medium mb-1">Description</h4>
                            <p className="text-sm text-secondary dark:text-neutral-400">
                              {agent.description || 'No description provided'}
                            </p>
                          </div>
                        </div>
                      </div>
                    </CollapsibleContent>
                  </div>
                </Collapsible>
              ))}
            </>
          ) : (
            <EmptyActionView />
          )}
          {/* Default Actions */}
          {defaultActions.length > 0 && (
            <>
              <div className="pt-4">
                <Body className="text-sm font-medium mt-8 mb-4">Default Actions</Body>
              </div>
              {defaultActions.map((action) => (
                <Collapsible
                  key={action.name}
                  open={expandedAction === action.name}
                  onOpenChange={() =>
                    setExpandedAction(expandedAction === action.name ? null : action.name)
                  }
                >
                  <div className="rounded-lg bg-background-secondary dark:bg-neutral-800/30 border border-border overflow-hidden">
                    <CollapsibleTrigger className="w-full">
                      <div className="flex items-center justify-between p-1.5">
                        <div className="flex items-center gap-3">
                          <div className="text-sm">{action.name}</div>
                          <APIMethodChip method="POST" />
                        </div>
                        <div className="flex items-center gap-3">
                          <Badge variant="secondary" className="bg-blue-600/20 text-blue-400">
                            Default Action
                          </Badge>
                          {expandedAction === action.name ? (
                            <ChevronDown className="h-5 w-5" />
                          ) : (
                            <ChevronRight className="h-5 w-5" />
                          )}
                        </div>
                      </div>
                    </CollapsibleTrigger>
                    <CollapsibleContent>
                      <div className="p-4 space-y-6">
                        <div className="flex items-start justify-between">
                          <div className="space-y-4">
                            <div className="space-y-1">
                              <BodySmall>Description</BodySmall>
                              <BodySmall className="text-sm text-secondary dark:text-neutral-400">
                                {action.description}
                              </BodySmall>
                            </div>
                            <div className="flex gap-6">
                              <div className="flex flex-col space-y-2">
                                <BodySmall>Method</BodySmall>
                                <Badge
                                  variant="secondary"
                                  className="bg-background-secondary dark:bg-neutral-800 py-[5px] px-2"
                                >
                                  POST
                                </Badge>
                              </div>
                              <div className="flex flex-col space-y-2">
                                <BodySmall>LLM Access</BodySmall>
                                <Badge
                                  variant="secondary"
                                  className="bg-green-800/50 py-[5px] px-2"
                                >
                                  Available
                                </Badge>
                              </div>
                            </div>
                          </div>
                        </div>
                      </div>
                    </CollapsibleContent>
                  </div>
                </Collapsible>
              ))}
            </>
          )}
        </div>
      </div>
    </TextContainer>
  );
};
