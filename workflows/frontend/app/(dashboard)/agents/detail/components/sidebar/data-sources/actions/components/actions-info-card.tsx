'use client';

import { APP_ROUTES } from '@/app/routes';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { cn } from '@/lib/utils';
import { ArrowRight, Zap, Code, ChevronDown, Info } from 'lucide-react';
import { useRouter } from 'next/navigation';
import * as React from 'react';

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
        <span className="text-lg font-medium">Dynamic actions</span>
        <p className="text-secondary dark:text-neutral-400 text-sm">
          Enable your Agent to perform real-time actions during conversations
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
    <div className="grid grid-cols-2 gap-3 mb-3">
      <FeatureItem
        icon={<Zap className="h-3.5 w-3.5 text-brand-400" />}
        title="Real-time data"
        description="Access live information and perform dynamic operations during conversations"
      />
      <FeatureItem
        icon={<Code className="h-3.5 w-3.5 text-brand-400" />}
        title="API integration"
        description="Connect to your existing APIs and services seamlessly"
      />
    </div>
  );
};

const CardFooter = () => {
  const router = useRouter();

  const handleManageActions = () => {
    router.push(APP_ROUTES.ACTIONS.ROOT);
  };

  return (
    <div className="flex items-center">
      <Button
        variant="link"
        className="text-brand-400 text-xs p-0 h-auto"
        onClick={handleManageActions}
      >
        <span>Manage your actions</span>
        <ArrowRight className="h-3 w-3 ml-0.5" />
      </Button>
    </div>
  );
};

const HowActionsWork = () => {
  return (
    <div className="mb-4 p-3 rounded-lg bg-brand-500/10 border border-brand-500/30">
      <div className="flex gap-2 mb-1">
        <Info className="h-4 w-4 text-brand-400 flex-shrink-0 mt-0.5" />
        <div>
          <h4 className="font-medium text-brand-400 mb-1 text-sm">How actions work</h4>
          <h4 className="font-medium text-brand-400 mb-1"></h4>
          <p className="text-xs text-secondary dark:text-neutral-300">
            Actions allow your Agent to fetch real-time data and perform operations during
            conversations. When relevant, the agent will automatically use these actions to provide
            up-to-date information.
          </p>
        </div>
      </div>
    </div>
  );
};

export const ActionsInfoCard = () => {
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
          <CardContent className="space-y-6 px-4 pb-4">
            <FeaturesGrid />
            <HowActionsWork />
            <CardFooter />
          </CardContent>
        </div>
      </div>
    </Card>
  );
};
