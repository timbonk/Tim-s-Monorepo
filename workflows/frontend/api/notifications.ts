import { get, post, deleteRequest } from './base';
import {
  Notification,
  NotificationsResponse,
  GetNotificationsParams,
} from '@/components/notifications/types';

const NOTIFICATIONS_BASE = '/notifications';

/**
 * Get notifications for the current user
 */
export const getNotifications = async (
  accessToken: string,
  params?: GetNotificationsParams,
): Promise<NotificationsResponse> => {
  const queryParams = new URLSearchParams();

  if (params?.is_read !== undefined) {
    queryParams.append('is_read', String(params.is_read));
  }
  if (params?.category) {
    queryParams.append('category', params.category);
  }
  if (params?.priority) {
    queryParams.append('priority', params.priority);
  }
  if (params?.limit) {
    queryParams.append('limit', String(params.limit));
  }
  if (params?.offset) {
    queryParams.append('offset', String(params.offset));
  }

  const url = `${NOTIFICATIONS_BASE}${queryParams.toString() ? `?${queryParams.toString()}` : ''}`;
  return get<NotificationsResponse>(url, {}, accessToken);
};

/**
 * Mark a single notification as read
 */
export const markAsRead = async (
  accessToken: string,
  notificationId: string,
): Promise<{ message: string }> => {
  return post<{ message: string }>(
    `${NOTIFICATIONS_BASE}/${notificationId}/mark_as_read`,
    {},
    {},
    accessToken,
  );
};

/**
 * Mark all notifications as read
 */
export const markAllAsRead = async (
  accessToken: string,
): Promise<{ message: string; count: number }> => {
  return post<{ message: string; count: number }>(
    `${NOTIFICATIONS_BASE}/mark_all_as_read`,
    {},
    {},
    accessToken,
  );
};

/**
 * Dismiss a notification (soft delete)
 */
export const dismissNotification = async (
  accessToken: string,
  notificationId: string,
): Promise<{ message: string }> => {
  return deleteRequest<{ message: string }>(
    `${NOTIFICATIONS_BASE}/${notificationId}/dismiss`,
    {},
    accessToken,
  );
};

/**
 * Get unread notification count
 */
export const getUnreadCount = async (accessToken: string): Promise<{ unread_count: number }> => {
  return get<{ unread_count: number }>(`${NOTIFICATIONS_BASE}/unread_count`, {}, accessToken);
};
