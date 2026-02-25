export enum NotificationType {
  INFO = 'info',
  SUCCESS = 'success',
  WARNING = 'warning',
  ERROR = 'error',
  TASK_COMPLETE = 'task_complete',
  SYSTEM_UPDATE = 'system_update',
}

export enum NotificationCategory {
  AGENT = 'agent',
  KNOWLEDGE_BASE = 'knowledge_base',
  ANALYTICS = 'analytics',
  SYSTEM = 'system',
  INTEGRATION = 'integration',
  BILLING = 'billing',
}

export enum NotificationPriority {
  LOW = 'low',
  MEDIUM = 'medium',
  HIGH = 'high',
  URGENT = 'urgent',
}

export interface Notification {
  id: string;
  org_id: string;
  team: string | null;
  user_id: string | null;
  title: string;
  message: string;
  type: NotificationType;
  category: NotificationCategory;
  priority: NotificationPriority;
  metadata: Record<string, any>;
  action_url?: string;
  action_label?: string;
  source_type: string;
  source_id?: string;
  is_read: boolean;
  is_dismissed: boolean;
  read_at?: string;
  expires_at?: string;
  created_at: string;
  time_ago: string;
}

export interface NotificationsResponse {
  notifications: Notification[];
  unread_count: number;
  total: number;
}

export interface GetNotificationsParams {
  is_read?: boolean;
  category?: NotificationCategory;
  priority?: NotificationPriority;
  limit?: number;
  offset?: number;
}
