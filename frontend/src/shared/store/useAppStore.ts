/**
 * Global application state store (Zustand + devtools).
 * Tracks: current page, global loading, WS status, progress, toasts, etc.
 *
 * V3 §9.3: 客户端状态用 Zustand 集中管理。
 * 业务状态拆多个 store（notification / app / stock / ...），本 store 只放"全局共享"。
 */

import type { WsStatus } from '@shared/types/common';
import { create } from 'zustand';
import { devtools } from 'zustand/middleware';

export interface SystemProgressDetail {
  // 因子计算进度
  factors_total?: number;
  factors_done?: number;
  factors_pending?: string[];
  current_factor?: string;
  rows_computed?: number;
  // K线拉取进度
  code?: string;
  kline_type?: string;
  segments_done?: number;
  segments_total?: number;
  // 通用
  task_id?: string;
}

export interface SystemProgressItem {
  id: string;
  message: string;
  percent: number;
  visible: boolean;
  detail?: SystemProgressDetail;
}

export interface UserNotification {
  id: string;
  type: 'info' | 'success' | 'warning' | 'error';
  title: string;
  message: string;
  timestamp: number;
  read: boolean;
}

interface AppState {
  /** Active page / module identifier */
  currentPage: string;
  setCurrentPage: (page: string) => void;

  /** Global loading indicator */
  isLoading: boolean;
  loadingText?: string;
  setLoading: (loading: boolean, text?: string) => void;

  /** WebSocket connection status */
  wsStatus: WsStatus;
  setWsStatus: (status: WsStatus) => void;

  /** 底部系统进度（K线加载、因子计算等） */
  systemProgress: Record<string, SystemProgressItem>;
  updateSystemProgress: (id: string, message: string, percent: number, detail?: SystemProgressDetail) => void;
  removeSystemProgress: (id: string) => void;
  hideSystemProgress: (id: string) => void;

  /** 用户侧通知（因子组合触发、系统崩溃、重要通知） */
  notifications: UserNotification[];
  addNotification: (notification: Omit<UserNotification, 'id' | 'timestamp' | 'read'>) => string;
  markNotificationRead: (id: string) => void;
  dismissNotification: (id: string) => void;
  clearNotifications: () => void;
  unreadCount: () => number;
}

export const useAppStore = create<AppState>()(
  devtools(
    (set, get) => ({
      currentPage: 'home',
      setCurrentPage: (currentPage) => set({ currentPage }),

      isLoading: false,
      loadingText: undefined,
      setLoading: (isLoading, loadingText) => set({ isLoading, loadingText }),

      wsStatus: 'disconnected',
      setWsStatus: (wsStatus) => set({ wsStatus }),

      systemProgress: {},
      updateSystemProgress: (id, message, percent, detail) =>
        set((s) => ({
          systemProgress: {
            ...s.systemProgress,
            [id]: {
              id,
              message,
              percent: Math.max(0, Math.min(100, percent)),
              visible: true,
              detail,
            },
          },
        })),
      removeSystemProgress: (id) =>
        set((s) => {
          const next = { ...s.systemProgress };
          delete next[id];
          return { systemProgress: next };
        }),
      hideSystemProgress: (id) =>
        set((s) => ({
          systemProgress: {
            ...s.systemProgress,
            [id]: { ...s.systemProgress[id], visible: false },
          },
        })),

      notifications: [],
      addNotification: (notification) => {
        const id = `notif-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
        set((s) => ({
          notifications: [{ ...notification, id, timestamp: Date.now(), read: false }, ...s.notifications].slice(0, 50),
        }));
        return id;
      },
      markNotificationRead: (id) =>
        set((s) => ({
          notifications: s.notifications.map((n) => (n.id === id ? { ...n, read: true } : n)),
        })),
      dismissNotification: (id) =>
        set((s) => ({
          notifications: s.notifications.filter((n) => n.id !== id),
        })),
      clearNotifications: () => set({ notifications: [] }),
      unreadCount: () => get().notifications.filter((n) => !n.read).length,
    }),
    { name: 'AppStore' },
  ),
);
