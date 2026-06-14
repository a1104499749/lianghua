/**
 * Notification store - 全局通知状态管理
 *
 * 设计要点：
 * - 基于 Zustand，零依赖；
 * - 自动去重（同 id 通知只保留最新一条，避免洪水刷屏）；
 * - 限制最大堆积数（FIFO 淘汰最旧的）；
 * - 提供分组订阅（按 source 模块过滤）。
 */

import { create } from 'zustand';
import { devtools } from 'zustand/middleware';
import type {
  CreateNotificationInput,
  Notification,
  NotificationSeverity,
} from '@/types/notification';

const MAX_STACK = 8; // 同一时刻屏幕最多展示多少条通知
let counter = 0;

function genId(): string {
  counter += 1;
  return `n-${Date.now().toString(36)}-${counter.toString(36)}`;
}

interface NotificationState {
  notifications: Notification[];

  /** 推入一条新通知；返回分配到的 id */
  notify: (input: CreateNotificationInput) => string;
  /** 关闭指定通知 */
  dismiss: (id: string) => void;
  /** 关闭全部 */
  clear: () => void;
  /** 关闭指定来源的所有通知 */
  clearBySource: (source: string) => void;
}

export const useNotificationStore = create<NotificationState>()(
  devtools(
    (set, get) => ({
      notifications: [],

      notify: (input) => {
        const id = input.id ?? genId();
        const item: Notification = {
          id,
          severity: input.severity,
          title: input.title,
          message: input.message,
          details: input.details,
          source: input.source,
          durationMs: input.durationMs,
          actions: input.actions,
          icon: input.icon,
          compact: input.compact,
          createdAt: Date.now(),
          dismissed: false,
        };

        set((state) => {
          // 同 id 视为更新：替换原条目并移到队首
          const existingIdx = state.notifications.findIndex((n) => n.id === id);
          let next: Notification[];
          if (existingIdx >= 0) {
            next = [...state.notifications];
            next.splice(existingIdx, 1);
            next.unshift(item);
          } else {
            next = [item, ...state.notifications];
          }
          // FIFO 限流
          if (next.length > MAX_STACK) {
            next = next.slice(0, MAX_STACK);
          }
          return { notifications: next };
        });

        return id;
      },

      dismiss: (id) => {
        set((state) => ({
          notifications: state.notifications.filter((n) => n.id !== id),
        }));
      },

      clear: () => set({ notifications: [] }),

      clearBySource: (source) => {
        set((state) => ({
          notifications: state.notifications.filter((n) => n.source !== source),
        }));
      },
    }),
    { name: 'NotificationStore' },
  ),
);

/* ------------------------------------------------------------------ */
/* 便捷 API：notify.success / error / warning / info / fromError     */
/* ------------------------------------------------------------------ */

/**
 * 同步的全局通知 API，组件外（事件回调、setTimeout 等）也可安全调用。
 */
export const notify = {
  success: (message: string, opts?: Omit<CreateNotificationInput, 'severity' | 'message'>) =>
    useNotificationStore.getState().notify({ ...opts, message, severity: 'success' }),
  error: (message: string, opts?: Omit<CreateNotificationInput, 'severity' | 'message'>) =>
    useNotificationStore.getState().notify({ ...opts, message, severity: 'error' }),
  warning: (message: string, opts?: Omit<CreateNotificationInput, 'severity' | 'message'>) =>
    useNotificationStore.getState().notify({ ...opts, message, severity: 'warning' }),
  info: (message: string, opts?: Omit<CreateNotificationInput, 'severity' | 'message'>) =>
    useNotificationStore.getState().notify({ ...opts, message, severity: 'info' }),

  /**
   * 从 Error 对象自动生成通知。
   * - 优先使用 (err as any).userMessage
   * - 其次 err.message
   * - 最后回退到 fallback
   */
  fromError: (err: unknown, fallback = '操作失败', opts?: Omit<CreateNotificationInput, 'severity' | 'message' | 'title' | 'details'>) => {
    const e = err as { userMessage?: string; message?: string; stack?: string } | null;
    const message = (e && (e.userMessage || e.message)) || fallback;
    const details = import.meta.env.DEV && e?.stack ? e.stack : undefined;
    return useNotificationStore.getState().notify({
      ...opts,
      message,
      severity: 'error',
      details,
    });
  },

  dismiss: (id: string) => useNotificationStore.getState().dismiss(id),
  clear: () => useNotificationStore.getState().clear(),
};

/* ------------------------------------------------------------------ */
/* 便捷 Hook：从错误对象直接触发通知                                */
/* ------------------------------------------------------------------ */
export function useNotifyError() {
  return (err: unknown, fallback = '操作失败') => notify.fromError(err, fallback);
}

export type { Notification, NotificationSeverity };
