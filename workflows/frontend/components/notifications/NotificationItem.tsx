'use client';

import React from 'react';
import { useRouter } from 'next/navigation';
import { X, Bell } from 'lucide-react';
import { cn } from '@/lib/utils';
import { Notification, NotificationType, NotificationPriority } from './types';
import { Button } from '@/components/ui/button';

interface NotificationItemProps {
  notification: Notification;
  onMarkAsRead: (notificationId: string) => void;
  onDismiss: (notificationId: string) => void;
}

export const NotificationItem = ({
  notification,
  onMarkAsRead,
  onDismiss,
}: NotificationItemProps) => {
  const router = useRouter();

  const handleClick = () => {
    if (!notification.is_read) {
      onMarkAsRead(notification.id);
    }
    if (notification.action_url) {
      router.push(notification.action_url);
    }
  };

  const handleDismiss = (e: React.MouseEvent) => {
    e.stopPropagation();
    onDismiss(notification.id);
  };

  return (
    <div
      className={cn(
        'group relative px-4 py-3 cursor-pointer transition-colors hover:bg-hover',
        notification.is_read ? 'opacity-60' : '',
        'border-l-2',
        notification.priority === NotificationPriority.URGENT && 'border-l-red-500',
        notification.priority === NotificationPriority.HIGH && 'border-l-orange-500',
        (notification.priority === NotificationPriority.MEDIUM ||
          notification.priority === NotificationPriority.LOW) &&
          'border-l-transparent',
      )}
      onClick={handleClick}
    >
      <div className="flex items-start gap-3">
        {/* Icon - Notion style circular avatar */}
        <div className="flex-shrink-0 w-6 h-6 rounded-full bg-border/70 flex items-center justify-center text-[10px] font-semibold text-secondary mt-0.5">
          I
        </div>

        {/* Content */}
        <div className="flex-1 min-w-0">
          <div className="flex items-start justify-between gap-2">
            <div className="flex-1 min-w-0">
              <h4 className="text-sm text-primary font-medium mb-0.5 truncate">
                {notification.title}
              </h4>
              <p className="text-sm text-secondary line-clamp-2 mb-1">{notification.message}</p>
            </div>

            <div className="flex flex-col items-end flex-shrink-0">
              <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
                <Button
                  variant="ghost"
                  size="sm"
                  className="h-7 w-7 p-0 text-secondary hover:text-primary hover:bg-hover rounded focus-visible:ring-0 focus-visible:ring-offset-0"
                  onClick={(e) => {
                    e.stopPropagation();
                    if (!notification.is_read) {
                      onMarkAsRead(notification.id);
                    }
                  }}
                  title="Mark as read"
                >
                  <Bell className="h-3.5 w-3.5" />
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  className="h-7 w-7 p-0 text-secondary hover:text-primary hover:bg-hover rounded focus-visible:ring-0 focus-visible:ring-offset-0"
                  onClick={handleDismiss}
                  title="Dismiss"
                >
                  <X className="h-3.5 w-3.5" />
                </Button>
              </div>
            </div>
          </div>

          <div className="mt-1.5 flex items-center justify-between gap-2">
            {notification.action_label && notification.action_url ? (
              <Button
                variant="ghost"
                size="sm"
                className="h-6 px-2 text-xs text-secondary hover:text-primary hover:bg-hover border-0 focus-visible:ring-0 focus-visible:ring-offset-0"
                onClick={(e) => {
                  e.stopPropagation();
                  handleClick();
                }}
              >
                {notification.action_label}
              </Button>
            ) : (
              <div className="flex-1" />
            )}

            <div className="flex items-center gap-2 flex-shrink-0">
              <span className="text-xs text-secondary">{notification.time_ago}</span>
              {!notification.is_read && <div className="w-2 h-2 rounded-full bg-blue-500" />}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
