'use client';

import { FixedDisplayCard } from '.';
import { DisplayCard } from '@/components/custom/display-cards';
import { Code2, Boxes, Puzzle, TerminalSquare } from 'lucide-react';

interface CodeBlocksEmptyDisplayCardsProps {
  cards?: DisplayCard[];
}

const CodeBlocksEmptyDisplayCards = ({ cards }: CodeBlocksEmptyDisplayCardsProps) => {
  const defaultCards: DisplayCard[] = [
    {
      icon: <Code2 className="size-4 text-cyan-300" />,
      title: 'Reusable Code',
      description: 'Share logic across agents',
      date: 'Templates',
      iconClassName: 'text-cyan-500',
      titleClassName: 'text-cyan-500',
      className:
        '[grid-area:stack] hover:-translate-y-2 hover:scale-105 z-10 hover:z-40 transition-all duration-300',
    },
    {
      icon: <Boxes className="size-4 text-violet-300" />,
      title: 'Executable Blocks',
      description: 'Versioned code snippets',
      date: 'Blocks',
      iconClassName: 'text-violet-500',
      titleClassName: 'text-violet-500',
      className:
        '[grid-area:stack] translate-x-8 translate-y-4 hover:translate-y-2 hover:scale-105 z-20 hover:z-40 transition-all duration-300',
    },
    {
      icon: <TerminalSquare className="size-4 text-emerald-300" />,
      title: 'Post-Conversation',
      description: 'Run after sessions end',
      date: 'Automation',
      iconClassName: 'text-emerald-500',
      titleClassName: 'text-emerald-500',
      className:
        '[grid-area:stack] translate-x-16 translate-y-8 hover:translate-y-6 hover:scale-105 z-30 hover:z-40 transition-all duration-300',
    },
    {
      icon: <Puzzle className="size-4 text-amber-300" />,
      title: 'Plug & Play',
      description: 'Attach anywhere in minutes',
      date: 'Integrations',
      iconClassName: 'text-amber-500',
      titleClassName: 'text-amber-500',
      className:
        '[grid-area:stack] -translate-x-8 -translate-y-4 hover:-translate-y-6 hover:scale-105 z-0 hover:z-40 transition-all duration-300',
    },
  ];

  const displayCards = cards || defaultCards;

  return (
    <div className="relative grid [grid-template-areas:'stack'] place-items-center w-full h-64 opacity-100 animate-in fade-in-0 duration-700">
      {displayCards.map((cardProps, index) => (
        <FixedDisplayCard key={index} {...cardProps} />
      ))}
    </div>
  );
};

export default CodeBlocksEmptyDisplayCards;
