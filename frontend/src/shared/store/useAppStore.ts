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

interface ProgressPayload {
  task_id?: string;
  detail?: string;
  progress?: number;
  status?: string;
  current?: number;
  total?: number;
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

  /** Progress bar state */
  progressMessage: string;
  progressPercent: number;
  progressVisible: boolean;
  progressTaskId: string;
  showProgress: (payload: ProgressPayload) => void;
  hideProgress: () => void;
}

export const useAppStore = create<AppState>()(
  devtools(
    (set) => ({
      currentPage: 'home',
      setCurrentPage: (currentPage) => set({ currentPage }),

      isLoading: false,
      loadingText: undefined,
      setLoading: (isLoading, loadingText) => set({ isLoading, loadingText }),

      wsStatus: 'disconnected',
      setWsStatus: (wsStatus) => set({ wsStatus }),

      progressMessage: '',
      progressPercent: 0,
      progressVisible: false,
      progressTaskId: '',
      showProgress: (payload) =>
        set({
          progressVisible: true,
          progressMessage: payload.detail ?? payload.status ?? '',
          progressPercent: payload.progress ?? 0,
          progressTaskId: payload.task_id ?? '',
        }),
      hideProgress: () => set({ progressVisible: false, progressPercent: 0, progressMessage: '' }),
    }),
    { name: 'AppStore' },
  ),
);
