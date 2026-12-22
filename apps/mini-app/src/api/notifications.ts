import { apiRequest } from './client'
import type { NotificationHistory, NotificationPreferences } from './types'

export function getNotificationPreferences(): Promise<NotificationPreferences> {
  return apiRequest<NotificationPreferences>('/me/notification-preferences')
}

export function patchNotificationPreferences(
  changes: Partial<NotificationPreferences>,
): Promise<NotificationPreferences> {
  return apiRequest<NotificationPreferences>('/me/notification-preferences', {
    method: 'PATCH',
    body: JSON.stringify(changes),
  })
}

export function getNotificationHistory(): Promise<NotificationHistory> {
  return apiRequest<NotificationHistory>('/me/notifications?limit=50')
}
