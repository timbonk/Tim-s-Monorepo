'use client';

import { DisplayCard } from '@/components/custom/display-cards';
import { Computer, Globe, Phone, Tag, Sparkles } from 'lucide-react';
import { FixedDisplayCard } from '.';

interface TagsEmptyDisplayCardsProps {
  cards?: DisplayCard[];
}

const TagsEmptyDisplayCards = ({ cards }: TagsEmptyDisplayCardsProps) => {
  const defaultCards = [
    {
      icon: <Tag className="size-4 text-blue-300" />,
      title: 'Manual Tagging',
      description: 'Categorize tickets with custom tags',
      date: 'Ticket organization',
      iconClassName: 'text-blue-500',
      titleClassName: 'text-blue-500',
      className:
        "[grid-area:stack] hover:-translate-y-10 before:absolute before:w-[100%] before:outline-1 before:rounded-xl before:outline-border before:h-[100%] before:content-[''] before:bg-blend-overlay before:bg-background/50 grayscale-[100%] hover:before:opacity-0 before:transition-opacity before:duration:700 hover:grayscale-0 before:left-0 before:top-0",
    },
    {
      icon: <Sparkles className="size-4 text-violet-300" />,
      title: 'AI Auto-Tagging',
      description: 'Smart tagging after customer calls',
      date: 'Automated categorization',
      iconClassName: 'text-violet-500',
      titleClassName: 'text-violet-500',
      className:
        "[grid-area:stack] translate-x-16 translate-y-10 hover:-translate-y-10 before:absolute before:w-[100%] before:outline-1 before:rounded-xl before:outline-border before:h-[100%] before:content-[''] before:bg-blend-overlay before:bg-background/50 grayscale-[100%] hover:before:opacity-0 before:transition-opacity before:duration:700 hover:grayscale-0 before:left-0 before:top-0",
    },
    {
      icon: <Computer className="size-4 text-green-300" />,
      title: 'Tag Management',
      description: 'Create and modify ticket tags',
      date: 'Customization options',
      iconClassName: 'text-green-500',
      titleClassName: 'text-green-500',
      className: '[grid-area:stack] translate-x-32 translate-y-20 hover:translate-y-10',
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
