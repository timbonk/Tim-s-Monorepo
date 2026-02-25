'use client';

import { DisplayCard } from '@/components/custom/display-cards';
import { FileText, Database, BookOpen } from 'lucide-react';
import { FixedDisplayCard } from '.';

interface KnowledgeBaseEmptyDisplayCardsProps {
  cards?: DisplayCard[];
}

const KnowledgeBaseEmptyDisplayCards = ({ cards }: KnowledgeBaseEmptyDisplayCardsProps) => {
  const defaultCards = [
    {
      icon: <FileText className="size-4 text-blue-300" />,
      title: 'Document Library',
      description: 'Upload and organize your documents',
      date: 'PDF, DOCX, TXT',
      iconClassName: 'text-blue-500',
      titleClassName: 'text-blue-500',
      className:
        "[grid-area:stack] hover:-translate-y-10 before:absolute before:w-[100%] before:outline-1 before:rounded-xl before:outline-border before:h-[100%] before:content-[''] before:bg-blend-overlay before:bg-background/50 grayscale-[100%] hover:before:opacity-0 before:transition-opacity before:duration:700 hover:grayscale-0 before:left-0 before:top-0",
    },
    {
      icon: <Database className="size-4 text-violet-300" />,
      title: 'Vector Database',
      description: 'Store and retrieve semantic information',
      date: 'RAG System',
      iconClassName: 'text-violet-500',
      titleClassName: 'text-violet-500',
      className:
        "[grid-area:stack] translate-x-16 translate-y-10 hover:-translate-y-10 before:absolute before:w-[100%] before:outline-1 before:rounded-xl before:outline-border before:h-[100%] before:content-[''] before:bg-blend-overlay before:bg-background/50 grayscale-[100%] hover:before:opacity-0 before:transition-opacity before:duration:700 hover:grayscale-0 before:left-0 before:top-0",
    },
    {
      icon: <BookOpen className="size-4 text-green-300" />,
      title: 'Knowledge Sources',
      description: 'Connect to external knowledge sources',
      date: 'Web & APIs',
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

export default KnowledgeBaseEmptyDisplayCards;
