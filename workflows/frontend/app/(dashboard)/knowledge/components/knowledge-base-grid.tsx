import { KnowledgeBase } from '../types';
import { KnowledgeBaseCard } from './knowledge-base-card';

interface KnowledgeBaseGridProps {
  knowledgeBases: KnowledgeBase[];
}

export const KnowledgeBaseGrid = ({ knowledgeBases }: KnowledgeBaseGridProps) => {
  return (
    <div className="grid md:grid-cols-1 lg:grid-cols-2 gap-4">
      {knowledgeBases.map((kb) => (
        <KnowledgeBaseCard key={kb.id} kb={kb} />
      ))}
    </div>
  );
};
