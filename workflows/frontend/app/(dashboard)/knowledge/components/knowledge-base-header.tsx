import Link from 'next/link';

export const KnowledgeBaseHeader = () => {
  return (
    <div>
      <Link href="/knowledge">
        <span className="text-2xl font-bold tracking-tight">Knowledge Base</span>
      </Link>
    </div>
  );
};
