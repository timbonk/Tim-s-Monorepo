'use client';

import { SystemPromptStatus } from '@/app/(dashboard)/agents/types';
import { APP_ROUTES } from '@/app/routes';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { selectedAgentAtom } from '@/jotai/agents';
import { cn } from '@/lib/utils';
import { useAtomValue } from 'jotai';
import { ArrowRight, MessageSquare, Database, ChevronDown, Info } from 'lucide-react';
import { useRouter } from 'next/navigation';
import * as React from 'react';
import { useIsAgentLocked } from '@/app/(dashboard)/agents/hooks/useIsAgentLocked';

interface CardHeaderProps {
  isExpanded: boolean;
  onToggle: () => void;
}

const CardHeader = ({ isExpanded, onToggle }: CardHeaderProps) => {
  return (
    <div
      className="flex justify-between items-start p-4 cursor-pointer hover:bg-hover dark:hover:bg-neutral-800/20 transition-colors"
      onClick={onToggle}
    >
      <div className="space-y-0.5">
        <span className="text-lg font-medium">Knowledge base</span>
        <p className="text-secondary dark:text-neutral-400 text-sm">
          Enhance your Agent's capabilities with custom knowledge
        </p>
      </div>
      <div className="flex gap-2">
        <ChevronDown
          className={cn(
            'h-3.5 w-3.5 text-secondary dark:text-neutral-400 transition-transform duration-200',
            isExpanded ? 'transform rotate-180' : '',
          )}
        />
      </div>
    </div>
  );
};

interface FeatureItemProps {
  icon: React.ReactNode;
  title: string;
  description: string;
}

const FeatureItem = ({ icon, title, description }: FeatureItemProps) => {
  return (
    <div className="space-y-1">
      <div className="flex items-center gap-1.5">
        {icon}
        <h3 className="font-medium text-sm">{title}</h3>
      </div>
      <p className="text-secondary dark:text-neutral-400 text-sm font-light">{description}</p>
    </div>
  );
};

const FeaturesGrid = () => {
  return (
    <div className="grid grid-cols-2 gap-3">
      <FeatureItem
        icon={<Database className="h-3.5 w-3.5 text-brand-400" />}
        title="Custom context"
        description="Connect knowledge bases to provide your agent with specific domain expertise"
      />
      <FeatureItem
        icon={<MessageSquare className="h-3.5 w-3.5 text-brand-400" />}
        title="Accurate responses"
        description="Get more precise and relevant answers based on your data"
      />
    </div>
  );
};

const CardFooter = () => {
  const router = useRouter();
  const selectedAgent = useAtomValue(selectedAgentAtom);
  const isAgentDisabled = useIsAgentLocked(selectedAgent);

  function handleManageKnowledgeBase() {
    router.push(APP_ROUTES.KNOWLEDGE.ROOT);
  }

  return (
    <div className="flex items-center">
      <Button
        variant="link"
        className="text-brand-400 text-xs p-0 h-auto"
        onClick={handleManageKnowledgeBase}
        disabled={isAgentDisabled}
      >
        <span>Manage your knowledge base</span>
        <ArrowRight className="h-3 w-3 ml-0.5" />
      </Button>
    </div>
  );
};

// Priority explanation component
const PriorityExplanation = () => {
  return (
    <div className="mb-4 p-3 rounded-lg bg-brand-500/10 border border-brand-500/30">
      <div className="flex gap-2 mb-1">
        <Info className="h-4 w-4 text-brand-400 flex-shrink-0 mt-0.5" />
        <div>
          <h4 className="font-medium text-brand-400 mb-1 text-sm">How priority works</h4>
          <p className="text-xs text-secondary dark:text-neutral-300">
            When answering questions, documents from higher priority knowledge bases are searched
            first. This ensures the most relevant information is used in responses.
          </p>
        </div>
      </div>
    </div>
  );
};

export const KnowledgeInfoCard = () => {
  const [isExpanded, setIsExpanded] = React.useState(false);

  return (
    <Card className="bg-background-secondary dark:bg-neutral-800/50 border-border space-y-2">
      <CardHeader isExpanded={isExpanded} onToggle={() => setIsExpanded(!isExpanded)} />
      <div
        className={cn(
          'grid transition-all duration-200 ease-in-out',
          isExpanded ? 'grid-rows-[1fr]' : 'grid-rows-[0fr]',
        )}
      >
        <div className="overflow-hidden">
          <CardContent className="flex flex-col space-y-6 px-4 pb-4">
            <FeaturesGrid />
            <PriorityExplanation />
            <CardFooter />
          </CardContent>
        </div>
      </div>
    </Card>
  );
};
