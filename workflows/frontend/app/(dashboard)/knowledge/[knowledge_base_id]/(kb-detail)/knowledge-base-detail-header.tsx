import { getTaskStatus, updateKnowledgeBase } from '../../actions';
import { DocumentUploadTask, KBDocumentsTaskStatus, KnowledgeBase } from '../../types';
import { EditKnowledgeBaseModal } from './knowledge-base-edit-modal';
import { UploadModal } from './upload-jsonl';
import Loading from '@/app/components/base/loading';
import { RootState } from '@/app/state';
import { setKnowledgeBases } from '@/app/state/knowledgeBaseSlice';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { cn } from '@/lib/utils';
import { useAtomValue } from 'jotai';
import { useState } from 'react';
import { useEffect } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import { toast } from 'sonner';
import { useActiveTeamHeader } from '@/hooks/useTeams';

interface KnowledgeBaseDetailHeaderProps {
  kb: KnowledgeBase;
}

export const KnowledgeBaseDetailHeader = ({ kb }: KnowledgeBaseDetailHeaderProps) => {
  return (
    <div className="flex justify-between gap-2">
      <div className="flex flex-col gap-2 max-w-[50%]">
        {/* Title & Task Status */}
        <div className="flex items-center gap-2">
          <KnowledgeBaseTitle kb={kb} />
          {/* <TaskStatus kb={kb} /> */}
        </div>

        {/* Description */}
        <KnowledgeBaseDescription kb={kb} />
      </div>

      <UploadModal kb={kb} />
    </div>
  );
};

const KnowledgeBaseTitle = ({ kb }: { kb: KnowledgeBase }) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const dispatch = useDispatch();
  const knowledgeBases = useSelector((state: RootState) => state.knowledge_base.knowledge_bases);
  const activeTeamId = useActiveTeamHeader();

  async function handleCopyId() {
    await navigator.clipboard.writeText(kb.id);
    toast.success('Knowledge base id copied to clipboard');
  }

  async function handleSave(updatedKb: KnowledgeBase) {
    await updateKnowledgeBase(accessToken as string, updatedKb, activeTeamId);
    const newKnowledgeBases = knowledgeBases.map((kb) => (kb.id === updatedKb.id ? updatedKb : kb));
    dispatch(setKnowledgeBases({ knowledgeBases: newKnowledgeBases }));
  }

  return (
    <div className="flex flex-col">
      {/* Id and Edit Button */}
      <div className="flex items-center mb-2">
        <code
          onClick={handleCopyId}
          className="text-sm text-muted-foreground hover:cursor-pointer hover:text-primary hover:bg-primary/10 rounded-md opacity-60"
        >
          {`(id: ${kb.id})`}
        </code>

        {/* Edit Button */}
        <EditKnowledgeBaseModal kb={kb} onSave={handleSave} />
      </div>
      {/* Name */}
      <div className="text-2xl font-semibold pb-2">{kb.name}</div>
    </div>
  );
};

const KnowledgeBaseDescription = ({ kb }: { kb: KnowledgeBase }) => {
  return (
    <p className="text-base text-muted-foreground leading-relaxed max-w-2xl">{kb.description}</p>
  );
};

interface TaskStatusProps {
  kb: KnowledgeBase;
}

// TODO: This component should re-render when user updates the Knowledge Base
export const TaskStatus = ({ kb }: TaskStatusProps) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const [uploadTask, setUploadTask] = useState<DocumentUploadTask | undefined>(undefined);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    async function fetchTaskStatus() {
      if (!accessToken) return;
      const task: DocumentUploadTask | null = await getTaskStatus(accessToken, kb.id);
      if (task) {
        setUploadTask(task);
      }
      setIsLoading(false);
    }
    fetchTaskStatus();
  }, [kb, accessToken]);

  const statusConfig = {
    [KBDocumentsTaskStatus.PROCESSING]: {
      color: 'bg-yellow-500/10 text-yellow-500 border-yellow-500/20',
      label: 'Processing',
      message: 'Uploading documents. This may take a few minutes.',
    },
    [KBDocumentsTaskStatus.STARTED]: {
      color: 'bg-yellow-500/10 text-yellow-500 border-yellow-500/20',
      label: 'Processing',
      message: 'Uploading documents. This may take a few minutes.',
    },
    [KBDocumentsTaskStatus.COMPLETED]: {
      color: 'bg-green-500/10 text-green-500 border-green-500/20',
      label: 'Completed',
      message: 'Documents uploaded and ready for use.',
    },
    [KBDocumentsTaskStatus.FAILED]: {
      color: 'bg-red-500/10 text-red-500 border-red-500/20',
      label: 'Failed',
      message: 'Error uploading documents. Please try again.',
    },
  };

  if (!uploadTask || uploadTask.status === 'NOT_FOUND') {
    return null;
  }

  // If task was updated more than 1 day ago, show nothing
  if (uploadTask.updated_at * 1000 < Date.now() - 24 * 60 * 60 * 1000) {
    return null;
  }

  const config = statusConfig[uploadTask.status];

  return isLoading ? (
    <div className="inline-flex items-center px-3 py-1 rounded-md border text-sm font-medium bg-muted/50">
      <Loading />
    </div>
  ) : (
    <div
      className={cn(
        'inline-flex items-center px-3 py-1 rounded-md border',
        'text-sm font-medium',
        config.color,
        uploadTask?.status === 'PROCESSING' && 'relative',
      )}
    >
      <span className="relative mr-2 font-semibold">{config.label}:</span>
      <span className="text-sm font-light opacity-80">{config.message}</span>
    </div>
  );
};
