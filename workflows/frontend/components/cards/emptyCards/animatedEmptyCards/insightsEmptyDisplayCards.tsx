'use client';

import { DisplayCard } from '@/components/custom/display-cards';
import { TrendingUp, LineChart, BarChart2 } from 'lucide-react';
import { FixedDisplayCard } from '.';

interface InsightsEmptyDisplayCardsProps {
  cards?: DisplayCard[];
}

const InsightsEmptyDisplayCards = ({ cards }: InsightsEmptyDisplayCardsProps) => {
  const defaultCards = [
    {
      icon: <TrendingUp className="size-4 text-blue-300" />,
      title: 'Resolution Rate Action Plan',
      description: 'Identify knowledge gaps to increase first-contact resolution by 17%',
      date: '+17% Resolution Potential',
      iconClassName: 'text-blue-500',
      titleClassName: 'text-blue-500',
      className:
        "[grid-area:stack] hover:-translate-y-10 before:absolute before:w-[100%] before:outline-1 before:rounded-xl before:outline-border before:h-[100%] before:content-[''] before:bg-blend-overlay before:bg-background/50 grayscale-[100%] hover:before:opacity-0 before:transition-opacity before:duration:700 hover:grayscale-0 before:left-0 before:top-0",
    },
    {
      icon: <LineChart className="size-4 text-violet-300" />,
      title: 'Sentiment Improvement',
      description: 'Reduce negative interactions by 8% with targeted agent training',
      date: '+12% Satisfaction Score',
      iconClassName: 'text-violet-500',
      titleClassName: 'text-violet-500',
      className:
        "[grid-area:stack] translate-x-16 translate-y-10 hover:-translate-y-10 before:absolute before:w-[100%] before:outline-1 before:rounded-xl before:outline-border before:h-[100%] before:content-[''] before:bg-blend-overlay before:bg-background/50 grayscale-[100%] hover:before:opacity-0 before:transition-opacity before:duration:700 hover:grayscale-0 before:left-0 before:top-0",
    },
    {
      icon: <BarChart2 className="size-4 text-green-300" />,
      title: 'Response Time Optimization',
      description: 'Cut average response time by 35% with workflow improvements',
      date: '-35% Handle Time',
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

export default InsightsEmptyDisplayCards;
