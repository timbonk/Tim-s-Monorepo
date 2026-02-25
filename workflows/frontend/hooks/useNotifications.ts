import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom, activeOrgIdAtom } from '@/jotai/auth';
import { useDebounceAccessToken } from '@/hooks/auth/debounceAccessToken';
import {
  getNotifications,
  markAsRead,
  markAllAsRead,
  dismissNotification,
  getUnreadCount,
} from '@/api/notifications';
import {
  Notification,
  NotificationsResponse,
  GetNotificationsParams,
} from '@/components/notifications/types';
import { toast } from 'sonner';

// Query keys are unique identifiers for cached data
const QUERY_KEYS = {
  NOTIFICATIONS: 'notifications',
  UNREAD_COUNT: 'notifications.unread_count',
} as const;

/**
 * Hook to fetch notifications with polling
 */
export const useNotifications = (params?: GetNotificationsParams) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const orgId = useAtomValue(activeOrgIdAtom);
  const debounceAccessToken = useDebounceAccessToken(accessToken);

  return useQuery<NotificationsResponse>({
    queryKey: [
      QUERY_KEYS.NOTIFICATIONS,
      debounceAccessToken,
      orgId,
      params?.is_read,
      params?.category,
      params?.priority,
      params?.limit,
      params?.offset,
    ],
    queryFn: async () => {
      if (!debounceAccessToken) throw new Error('No access token available');
      return getNotifications(debounceAccessToken, params);
    },
    enabled: !!debounceAccessToken,
    refetchInterval: 30000, // Poll every 30 seconds
    placeholderData: (prev) => prev,
  });
};

/**
 * Hook to get unread notification count
 */
export const useUnreadCount = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const orgId = useAtomValue(activeOrgIdAtom);
  const debounceAccessToken = useDebounceAccessToken(accessToken);

  return useQuery<{ unread_count: number }>({
    queryKey: [QUERY_KEYS.UNREAD_COUNT, debounceAccessToken, orgId],
    queryFn: async () => {
      if (!debounceAccessToken) throw new Error('No access token available');
      return getUnreadCount(debounceAccessToken);
    },
    enabled: !!debounceAccessToken,
    refetchInterval: 30000, // Poll every 30 seconds
    placeholderData: (prev) => prev,
  });
};

/**
 * Hook to mark a single notification as read
 */
export const useMarkAsRead = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (notificationId: string) => {
      if (!accessToken) throw new Error('No access token available');
      return markAsRead(accessToken, notificationId);
    },
    onSuccess: () => {
      // Invalidate and refetch notifications
      queryClient.invalidateQueries({ queryKey: [QUERY_KEYS.NOTIFICATIONS] });
      queryClient.invalidateQueries({ queryKey: [QUERY_KEYS.UNREAD_COUNT] });
    },
    onError: (error) => {
      console.error('Failed to mark notification as read:', error);
      toast.error('Failed to mark notification as read');
    },
  });
};

/**
 * Hook to mark all notifications as read
 */
export const useMarkAllAsRead = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async () => {
      if (!accessToken) throw new Error('No access token available');
      return markAllAsRead(accessToken);
    },
    onSuccess: (data) => {
      // Invalidate and refetch notifications
      queryClient.invalidateQueries({ queryKey: [QUERY_KEYS.NOTIFICATIONS] });
      queryClient.invalidateQueries({ queryKey: [QUERY_KEYS.UNREAD_COUNT] });
      toast.success(`Marked ${data.count} notifications as read`);
    },
    onError: (error) => {
      console.error('Failed to mark all notifications as read:', error);
      toast.error('Failed to mark all notifications as read');
    },
  });
};

/**
 * Hook to dismiss a notification
 */
export const useDismissNotification = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (notificationId: string) => {
      if (!accessToken) throw new Error('No access token available');
      return dismissNotification(accessToken, notificationId);
    },
    onSuccess: () => {
      // Invalidate and refetch notifications
      queryClient.invalidateQueries({ queryKey: [QUERY_KEYS.NOTIFICATIONS] });
      queryClient.invalidateQueries({ queryKey: [QUERY_KEYS.UNREAD_COUNT] });
    },
    onError: (error) => {
      console.error('Failed to dismiss notification:', error);
      toast.error('Failed to dismiss notification');
    },
  });
};
