import {
  Accordion,
  AccordionItem,
  AccordionTrigger,
  AccordionContent,
} from '@/components/ui/accordion';
import { Card, CardHeader, CardContent } from '@/components/ui/card';
import React from 'react';

interface AgentCardProps {
  icon?: React.ReactNode;
  title: string;
  subtitle?: string;
  children: React.ReactNode;
  collapsible?: boolean;
}

const AgentCard: React.FC<AgentCardProps> = ({ icon, title, subtitle, children, collapsible }) => {
  const headerContent = (
    <CardHeader>
      <div className="flex items-center gap-3">
        {icon ? icon : null}
        <div>
          <h2 className="text-lg font-medium">{title}</h2>
          {subtitle && <p className="text-sm text-neutral-400">{subtitle}</p>}
        </div>
      </div>
    </CardHeader>
  );
  const bodyContent = <CardContent className="grow">{children}</CardContent>;

  if (collapsible) {
    return (
      <Card className="mb-4 last:mb-0 flex flex-col">
        <Accordion type="single" collapsible>
          <AccordionItem value={title}>
            <AccordionTrigger className="pr-8 [&_svg]:w-4 [&_svg]:h-4">
              <CardHeader>
                <div className="flex items-center gap-3">
                  {icon ? icon : null}
                  <div>
                    <h2 className="text-lg font-medium">{title}</h2>
                    {subtitle && <p className="text-sm text-neutral-400">{subtitle}</p>}
                  </div>
                </div>
              </CardHeader>
            </AccordionTrigger>
            <AccordionContent>
              <CardContent className="grow">{children}</CardContent>
            </AccordionContent>
          </AccordionItem>
        </Accordion>
      </Card>
    );
  }
  return (
    <Card className="mb-4 last:mb-0 flex flex-col">
      {headerContent}
      {bodyContent}
    </Card>
  );
};

export default AgentCard;
