'use client';

import { BaseBreadcrumb } from '../shared/base-breadcrumb';
import { KnowledgeBase } from '../types';
import { DocumentsTable } from './(kb-detail)/knowledge-base-table/knowledge-base-table';
import { APP_ROUTES } from '@/app/routes';
import { useKnowledgeBases } from '../page.state';
import { EmptyCard } from '@/app/components/cards/emptyCard';
import { Book, Copy } from 'lucide-react';
import { AuthRole } from '@/types/auth';
import { withProtectedRoute } from '@/hooks/auth/withProtectedRoute';
import { BodySmall } from '@/components/typography/brand';
import { truncateString } from '@/lib/strings/truncateString';
import { toast } from 'sonner';
import { useRouter } from 'next/navigation';

const KnowledgeBaseDetailPage = ({ params }: { params: { knowledge_base_id: string } }) => {
  const kb_id = params.knowledge_base_id;
  const router = useRouter();

  const { data: knowledgeBases, isLoading, isFetching } = useKnowledgeBases();

  const kb: KnowledgeBase | undefined = knowledgeBases?.find((kb) => kb.id === kb_id);

  if (!kb && !isLoading) {
    return (
      <EmptyCard
        header="Knowledge base not found"
        description="Please try refreshing or searching another knowledge base..."
        icon={Book}
      />
    );
  }

  async function handleCopyId() {
    if (kb?.id) {
      await navigator.clipboard.writeText(kb.id);
      toast.success('Knowledge base id copied to clipboard');
    }
  }

  return (
    <div className="flex flex-col h-screen">
      {/* Sticky Breadcrumb Header */}
      {kb && (
        <div className="sticky top-0 z-10 bg-card px-4 pt-4 pb-2">
          <div className="flex items-center">
            <BaseBreadcrumb
              items={[
                {
                  title: kb.name,
                  href: APP_ROUTES.KNOWLEDGE.DETAIL(kb.id),
                },
              ]}
              title="Knowledge Base"
              onTitleClick={() => router.push(APP_ROUTES.KNOWLEDGE.ROOT)}
            />
            <BodySmall className="ml-2" isSecondary={true}>
              ({truncateString({ str: kb.id, length: 10 })}{' '}
              {
                <Copy
                  className="h-3 w-3 mx-1 hover:text-primary cursor-pointer"
                  onClick={handleCopyId}
                />
              }
              )
            </BodySmall>
            {isFetching && (
              <div className="ml-2 w-3 h-3 border-2 border-primary border-t-transparent rounded-full animate-spin" />
            )}
          </div>
        </div>
      )}

      {/* Scrollable Content Section */}
      <div className="flex-1 overflow-y-auto overflow-x-hidden scrollbar-gutter-stable px-4">
        {isLoading && !kb ? (
          <div className="flex items-center justify-center h-[calc(100vh-100px)]">
            <div className="w-8 h-8 border-4 border-primary border-t-transparent rounded-full animate-spin" />
          </div>
        ) : (
          <div className="pb-16">
            <KnowledgeBaseView kb={kb} />
          </div>
        )}
      </div>
    </div>
  );
};

const KnowledgeBaseView = ({ kb }: { kb?: KnowledgeBase }) => {
  return (
    <div>
      <DocumentsTable kb={kb} />
    </div>
  );
};

export default withProtectedRoute(KnowledgeBaseDetailPage, AuthRole.MEMBER);
