import { Card } from '@/components/ui/card';
import { cn } from '@/lib/utils';
import { JSXElementConstructor } from 'react';

interface EmptyCardForGridProps {
  icon?: JSXElementConstructor<any>;
  title?: string;
  description?: string;
}

const EmptyCardForGrid = ({ icon: Icon, title, description }: EmptyCardForGridProps) => {
  return (
    <Card
      className={cn(
        'flex flex-col p-4 bg-background-secondary rounded-xl border-border/60 justify-between',
      )}
    >
      {Icon && (
        <div
          className={cn(
            'bg-background-color rounded-full p-4 w-12 h-12 flex items-center justify-center mb-4',
          )}
        >
          <Icon className="w-6 h-6 text-primary" />
        </div>
      )}
      <div>
        {title && <h3 className="text-md font-normal text-primary mb-2">{title}</h3>}
        {description && <p className={cn('text-secondary text-sm')}>{description}</p>}
      </div>
    </Card>
  );
};

export default EmptyCardForGrid;
