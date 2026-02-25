'use client';

import { DisplayCard } from '@/components/custom/display-cards';
import { TableProperties } from 'lucide-react';
import { FixedDisplayCard } from '.';
import { date } from 'zod';

interface TagsEmptyDisplayCardsProps {
  cards?: DisplayCard[];
}

const TagsEmptyDisplayCards = ({ cards }: TagsEmptyDisplayCardsProps) => {
  const defaultCards = [
    {
      icon: <TableProperties className="size-4 text-green-300" />,
      title: 'Custom Field Management',
      description: 'Create and modify custom fields',
      date: 'Customization options',
      iconClassName: 'text-green-500',
      titleClassName: 'text-green-500',
      className: '[grid-area:stack] hover:-translate-y-10',
    },
  ];

  const displayCards = cards || defaultCards;

  return (
    <div className="grid [grid-template-areas:'stack'] place-items-center opacity-100 animate-in fade-in-0 duration-700">
      {displayCards.map((cardProps, index) => (
        <FixedDisplayCard key={index} {...cardProps} />
      ))}
    </div>
  );
};

export default TagsEmptyDisplayCards;
