'use client';

import PlaygroundCard from '@/app/(dashboard)/agents/components/agent-card';
import { Button } from '@/components/ui/button';
import { CardContent } from '@/components/ui/card';
import { cn } from '@/lib/utils';
import { CheckCircle2, AlertCircle, FileSearch, FlaskConical, ArrowRight } from 'lucide-react';
import * as React from 'react';

interface FeatureItemProps {
  icon: React.ReactNode;
  title: string;
  description: string;
}

const FeatureItem = ({ icon, title, description }: FeatureItemProps) => {
  return (
    <div className="space-y-2">
      <div className="flex items-center gap-2">
        {icon}
        <h3 className="font-medium">{title}</h3>
      </div>
      <p className="text-sm text-neutral-400">{description}</p>
    </div>
  );
};

const FeaturesGrid = () => {
  return (
    <div className="grid grid-cols-2 gap-6 my-4">
      <FeatureItem
        icon={<FlaskConical className="h-4 w-4 text-purple-400" />}
        title="Test scenarios"
        description="Create and run test cases to verify your agent's responses and behavior"
      />
      <FeatureItem
        icon={<CheckCircle2 className="h-4 w-4 text-green-400" />}
        title="Expected outcomes"
        description="Define expected responses and validate against actual outputs"
      />
      <FeatureItem
        icon={<AlertCircle className="h-4 w-4 text-brand-400" />}
        title="Failure analysis"
        description="Detailed insights into test failures and debugging information"
      />
      <FeatureItem
        icon={<FileSearch className="h-4 w-4 text-blue-400" />}
        title="Test history"
        description="Track and review test results over time to ensure consistency"
      />
    </div>
  );
};

const CardFooter = () => {
  return (
    <div className="flex justify-start">
      <Button variant="link" className="text-purple-400 p-0">
        <span>Create a test</span>
        <ArrowRight className="h-4 w-4" />
      </Button>
    </div>
  );
};

export const TestsInfoCard = () => {
  return (
    <PlaygroundCard title="Test Cases" subtitle="Assign and create new test cases">
      <div className={cn('grid transition-all duration-200 ease-in-out')}>
        <div className="overflow-hidden">
          <CardContent className="pb-4">
            <FeaturesGrid />
            <CardFooter />
          </CardContent>
        </div>
      </div>
    </PlaygroundCard>
  );
};
