import { useState, useEffect, useCallback } from 'react';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { ChangeLog, PaginatedChangeLogs } from '../types';
import { fetchChangeLogs } from '../actions';
import { toast } from 'sonner';

export const PAGE_SIZE = 20;

export const useChangeLogs = (templateId: string) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const [logs, setLogs] = useState<ChangeLog[]>([]);
  const [page, setPage] = useState(1);
  const [hasMore, setHasMore] = useState(true);
  const [isLoading, setIsLoading] = useState(false);

  const loadLogs = useCallback(
    async (nextPage: number) => {
      if (!accessToken) return;
      setIsLoading(true);
      try {
        const data: PaginatedChangeLogs = await fetchChangeLogs({
          accessToken: accessToken,
          templateId: templateId,
          page: nextPage,
          itemsPerPage: PAGE_SIZE,
        });

        // If it's the first page, replace all logs
        if (nextPage === 1) {
          setLogs(data.change_logs);
        } else {
          // Otherwise append for pagination
          setLogs((prev) => [...prev, ...data.change_logs]);
        }

        setHasMore(data.pagination.has_next);
        setPage(nextPage);
      } catch (error) {
        toast.error(error instanceof Error ? error.message : 'Failed to load change logs');
      } finally {
        setIsLoading(false);
      }
    },
    [accessToken, templateId],
  );

  // Initial fetch or template change
  useEffect(() => {
    if (!templateId || !accessToken) return;

    let mounted = true;

    const initializeLogs = async () => {
      if (mounted) {
        setLogs([]);
        setPage(1);
        await loadLogs(1);
      }
    };

    initializeLogs();

    return () => {
      mounted = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [templateId, accessToken]);

  const loadMore = () => {
    if (hasMore && !isLoading) {
      loadLogs(page + 1);
    }
  };

  return { logs, isLoading, loadMore, hasMore };
};
