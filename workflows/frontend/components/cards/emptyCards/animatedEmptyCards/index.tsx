'use client';

import { ReactNode } from 'react';
import { Button } from '@/components/ui/button';
import { DisplayCard } from '@/components/custom/display-cards';
import { Body, BodySmall, Heading4, Heading5 } from '@/components/typography/brand';

interface EmptyStateProps {
  displayCards: ReactNode;
  title: string;
  description?: string;
  actionButton?: ReactNode;
}

// Create a shared wrapper component to fix text overflow in display cards
export const FixedDisplayCard = (props: any) => {
  const { title, description, ...rest } = props;

  return (
    <DisplayCard
      {...rest}
      title={title}
      description={description}
      className={`${props.className} overflow-hidden`}
      titleClassName={`${props.titleClassName || ''} truncate max-w-full`}
      descriptionClassName={`${props.descriptionClassName || ''} truncate max-w-full`}
    />
  );
};

const AnimatedEmptyState = ({
  displayCards,
  title,
  description,
  actionButton,
}: EmptyStateProps) => {
  return (
    <div className="flex flex-col items-center justify-center space-y-4 bg-background max-h-screen">
      <div className="flex min-h-[200px] w-full items-center justify-center pb-32">
        <div className="w-full max-w-3xl">{displayCards}</div>
      </div>
      <div className="text-center space-y-2">
        <Heading4 className="justify-center">{title}</Heading4>
        {description && <Body className="text-secondary text-center">{description}</Body>}
      </div>
      {actionButton}
    </div>
  );
};

export default AnimatedEmptyState;
