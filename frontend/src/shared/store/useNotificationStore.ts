/**
 * @deprecated - 保留但不再使用，Toast 统一由 shared/components/ui/Toast.tsx 提供
 *
 * Notification store (Zustand) - Toast 通知队列
 *
 * V3 §9.3: 客户端状态分两类 — UI 偏好 (useUIStore) + 业务状态（拆多个 store）
 * Notification 是最常用的全局 store，单独拆出便于 useNotification() 单独订阅。
 */

import type { Toast, ToastType } from '@shared/types/common';
import { create } from 'zustand';
import { devtools } from 'zustand/middleware';

interface NotificationState {
  toasts: Toast[];
  notify: (message: string, type?: ToastType, duration?: number) => string;
  dismiss: (id: string) => void;
  clear: () => void;
}

let nextId = 1;

export const useNotificationStore = create<NotificationState>()(
  devtools((set, get) => ({
    toasts: [],

    notify: (message, type = 'info', duration = 4000) => {
      const id = `toast-${nextId++}`;
      set((s) => ({ toasts: [...s.toasts, { id, message, type, duration }] }));

      if (duration > 0) {
        setTimeout(() => {
          get().dismiss(id);
        }, duration);
      }

      return id;
    },

    dismiss: (id) => {
      set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) }));
    },

    clear: () => {
      set({ toasts: [] });
    },
  })),
);

/** Top-level convenience (mimics V2 `notify()` global function) */
export function notify(message: string, type: ToastType = 'info', duration = 4000): string {
  return useNotificationStore.getState().notify(message, type, duration);
}
