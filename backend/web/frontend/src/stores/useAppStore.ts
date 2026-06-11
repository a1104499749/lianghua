/**
 * Global application state store (Zustand + devtools).
 * Tracks current page, loading state, WebSocket status, progress, toast notifications,
 * announcements, and strategies.
 *
 * Note: Notes state has been extracted to useNoteStore for better separation of concerns.
 */

import { create } from 'zustand';
import { devtools } from 'zustand/middleware';
import type { ToastType } from '@/types/common';
import type { Announcement } from '@/types/announcement';
import type { StrategyInfo } from '@/types/strategy';

interface Toast {
  id: string;
  message: string;
  type: ToastType;
}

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
  /** Global loading indicator */
  isLoading: boolean;
  /** Optional loading message */
  loadingText?: string;
  /** Toast notification queue */
  toasts: Toast[];

  /** WebSocket connection status */
  wsStatus: 'connected' | 'disconnected' | 'connecting';
  /** Progress message text */
  progressMessage: string;
  /** Progress percentage (0-100) */
  progressPercent: number;
  /** Whether progress bar is visible */
  progressVisible: boolean;
  /** Current task ID for progress tracking */
  progressTaskId: string;

  /** Announcements for current stock */
  announcements: Announcement[];
  /** Whether announcements are loading */
  announcementsLoading: boolean;

  /** Available strategies */
  strategies: StrategyInfo[];
  /** Currently selected strategy for analysis */
  selectedStrategy: StrategyInfo | null;

  // Actions
  setCurrentPage: (page: string) => void;
  setLoading: (loading: boolean, text?: string) => void;
  addToast: (message: string, type?: ToastType) => void;
  removeToast: (id: string) => void;
  clearToasts: () => void;

  setWsStatus: (status: 'connected' | 'disconnected' | 'connecting') => void;
  setProgress: (progress: ProgressPayload) => void;
  hideProgress: () => void;

  setAnnouncements: (announcements: Announcement[]) => void;
  setAnnouncementsLoading: (loading: boolean) => void;

  setStrategies: (strategies: StrategyInfo[]) => void;
  setSelectedStrategy: (strategy: StrategyInfo | null) => void;
}

let toastCounter = 0;

export const useAppStore = create<AppState>()(
  devtools(
    (set) => ({
      currentPage: 'indicators',
      isLoading: false,
      loadingText: undefined,
      toasts: [],

      wsStatus: 'disconnected',
      progressMessage: '',
      progressPercent: 0,
      progressVisible: false,
      progressTaskId: '',

      announcements: [],
      announcementsLoading: false,

      strategies: [],
      selectedStrategy: null,

      setCurrentPage: (page) =>
        set({ currentPage: page }, false, 'setCurrentPage'),

      setLoading: (loading, text) =>
        set(
          { isLoading: loading, loadingText: loading ? text : undefined },
          false,
          'setLoading',
        ),

      addToast: (message, type = 'info') => {
        const id = `toast-${++toastCounter}`;
        set(
          (state) => ({
            toasts: [...state.toasts, { id, message, type }],
          }),
          false,
          'addToast',
        );
        setTimeout(() => {
          set(
            (state) => ({
              toasts: state.toasts.filter((t) => t.id !== id),
            }),
            false,
            'removeToast/auto',
          );
        }, 4000);
      },

      removeToast: (id) =>
        set(
          (state) => ({
            toasts: state.toasts.filter((t) => t.id !== id),
          }),
          false,
          'removeToast',
        ),

      clearToasts: () => set({ toasts: [] }, false, 'clearToasts'),

      setWsStatus: (status) =>
        set({ wsStatus: status }, false, 'setWsStatus'),

      setProgress: (progress) => {
        const taskId = progress.task_id ?? '';
        const detail = progress.detail ?? '';
        let percent = progress.progress ?? 0;

        if (progress.current !== undefined && progress.total && progress.total > 0) {
          percent = Math.round((progress.current / progress.total) * 100);
        }

        const isDone = progress.status === 'done' || progress.status === 'error';
        if (isDone && percent === 0 && progress.status === 'done') {
          percent = 100;
        }

        set(
          {
            progressTaskId: taskId,
            progressMessage: detail,
            progressPercent: percent,
            progressVisible: !isDone || percent < 100,
          },
          false,
          'setProgress',
        );
      },

      hideProgress: () =>
        set(
          {
            progressVisible: false,
            progressMessage: '',
            progressPercent: 0,
            progressTaskId: '',
          },
          false,
          'hideProgress',
        ),

      setAnnouncements: (announcements) =>
        set({ announcements }, false, 'setAnnouncements'),

      setAnnouncementsLoading: (loading) =>
        set({ announcementsLoading: loading }, false, 'setAnnouncementsLoading'),

      setStrategies: (strategies) =>
        set({ strategies }, false, 'setStrategies'),

      setSelectedStrategy: (strategy) =>
        set({ selectedStrategy: strategy }, false, 'setSelectedStrategy'),
    }),
    { name: 'AppStore' },
  ),
);
