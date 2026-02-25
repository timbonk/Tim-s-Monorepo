'use client';

import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { cn } from '@/lib/utils';
import { ArrowRightLeft, RefreshCw, Check, ArrowRight } from 'lucide-react';
import * as React from 'react';

const HandlingMethodCard = ({
  icon,
  title,
  description,
  benefits,
  color,
}: {
  icon: React.ReactNode;
  title: string;
  description: string;
  benefits: string[];
  color: string;
}) => {
  return (
    <div
      className={cn(
        'p-4 rounded-lg border border-border',
        'bg-background-secondary hover:bg-hover transition-colors',
      )}
    >
      <div className="flex items-center gap-2 mb-2">
        {React.cloneElement(icon as React.ReactElement, {
          className: `h-3.5 w-3.5 ${color}`,
        })}
        <h3 className="text-sm font-medium">{title}</h3>
      </div>
      <p className="text-secondary text-sm mb-3">{description}</p>
      <div className="space-y-1.5">
        {benefits.map((benefit, index) => (
          <div key={index} className="flex items-start gap-1.5">
            <Check className={cn('h-3.5 w-3.5 mt-0.5', color)} />
            <span className="text-xs text-secondary">{benefit}</span>
          </div>
        ))}
      </div>
    </div>
  );
};

const HandlingMethods = () => {
  return (
    <div className="space-y-4">
      <div>
        <h3 className="text-sm font-medium mb-1">How do guardrails work?</h3>
        <p className="text-secondary text-sm mb-4">
          When a guardrail is triggered, your agent can handle the situation in one of two ways:
        </p>
      </div>

      <div className="grid md:grid-cols-2 gap-3">
        <HandlingMethodCard
          icon={<ArrowRightLeft className="h-6 w-6 text-purple-600 dark:text-purple-400" />}
          title="Transfer to Specialist"
          description="Hand off the conversation to a human."
          color="text-purple-600 dark:text-purple-400"
          benefits={[
            'Immediate transfer to human',
            'Reduces risk in high-stakes situations',
            'Ideal for legal, medical, or sensitive topics',
          ]}
        />

        <HandlingMethodCard
          icon={<RefreshCw className="h-6 w-6 text-teal-600 dark:text-teal-400" />}
          title="Fix & Continue"
          description="Correct problematic content and continue the conversation."
          color="text-teal-600 dark:text-teal-400"
          benefits={[
            'Automatically removes sensitive information',
            'Minimal disruption to user experience',
            'Ideal for content moderation',
          ]}
        />
      </div>
    </div>
  );
};

const CardFooter = () => {
  return (
    <div className="flex items-center mt-6">
      <Button variant="link" className="text-brand-400 text-xs p-0 h-auto">
        <span>Create guardrail</span>
        <ArrowRight className="h-3 w-3 ml-0.5" />
      </Button>
    </div>
  );
};
