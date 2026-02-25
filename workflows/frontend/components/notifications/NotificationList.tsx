'use client';

import React from 'react';
import { Loader2 } from 'lucide-react';
import { NotificationItem } from './NotificationItem';
import {
  useNotifications,
  useMarkAsRead,
  useDismissNotification,
  useMarkAllAsRead,
} from '@/hooks/useNotifications';
import { Button } from '@/components/ui/button';
import { ScrollArea } from '@/components/ui/scroll-area';

export const NotificationList = () => {
  const { data, isLoading, error } = useNotifications({ limit: 50 });
  const markAsReadMutation = useMarkAsRead();
  const dismissMutation = useDismissNotification();
  const markAllAsReadMutation = useMarkAllAsRead();

  const handleMarkAsRead = (notificationId: string) => {
    markAsReadMutation.mutate(notificationId);
  };

  const handleDismiss = (notificationId: string) => {
    dismissMutation.mutate(notificationId);
  };

  const handleMarkAllAsRead = () => {
    markAllAsReadMutation.mutate();
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-8 bg-background-secondary">
        <Loader2 className="h-6 w-6 animate-spin text-secondary" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="p-4 text-center text-destructive text-sm bg-background-secondary">
        Failed to load notifications. Please try again.
      </div>
    );
  }

  const notifications = data?.notifications || [];
  const unreadCount = data?.unread_count || 0;

  if (notifications.length === 0) {
    return (
      <div className="p-8 text-center bg-background-secondary">
        <p className="text-secondary text-sm mb-2">No notifications yet</p>
        <p className="text-secondary text-xs">
          You'll see notifications here when there's activity
        </p>
      </div>
    );
  }

  return (
    <div className="w-full max-w-md bg-background-secondary text-popover-foreground">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-border">
        <div>
          <h3 className="font-semibold text-base text-primary">Notifications</h3>
          {unreadCount > 0 && <p className="text-xs text-secondary mt-0.5">{unreadCount} unread</p>}
        </div>
        {unreadCount > 0 && (
          <Button
            variant="ghost"
            size="sm"
            onClick={handleMarkAllAsRead}
            disabled={markAllAsReadMutation.isPending}
            className="text-xs text-secondary hover:text-primary hover:bg-hover h-7 px-2 focus-visible:ring-0 focus-visible:ring-offset-0"
          >
            Mark all read
          </Button>
        )}
      </div>

      {/* Notification List */}
      <ScrollArea className="h-[500px] [&_[data-orientation=vertical]]:!w-1.5 [&_[data-orientation=vertical]]:opacity-40 [&_[data-orientation=vertical]]:hover:opacity-70 [&_.bg-border]:bg-border/40">
        <div className="divide-y divide-border">
          {notifications.map((notification) => (
            <NotificationItem
              key={notification.id}
              notification={notification}
              onMarkAsRead={handleMarkAsRead}
              onDismiss={handleDismiss}
            />
          ))}
        </div>
      </ScrollArea>
    </div>
  );
};
