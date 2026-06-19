/**
 * useReportStore — 报告领域业务状态
 *
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6
 * 业务状态落 domains/{x}/store/（不放 useGlobalStore）
 *
 * 持久化：localStorage（report-ui.v1）
 */

import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';
import type { ReportType } from '../types';

interface ReportUiState {
  /** 报告类型过滤（空 = 全部） */
  filterType: ReportType | '';
  /** 返回条数 */
  listLimit: number;
  /** 当前查看的报告 ID */
  selectedReportId: string | null;
  /** HTML 预览模式（true = iframe 预览，false = 下载） */
  previewMode: boolean;

  setFilterType: (type: ReportType | '') => void;
  setListLimit: (limit: number) => void;
  setSelectedReportId: (id: string | null) => void;
  setPreviewMode: (preview: boolean) => void;
  reset: () => void;
}

const DEFAULTS: Omit<
  ReportUiState,
  'setFilterType' | 'setListLimit' | 'setSelectedReportId' | 'setPreviewMode' | 'reset'
> = {
  filterType: '',
  listLimit: 100,
  selectedReportId: null,
  previewMode: true,
};

export const useReportStore = create<ReportUiState>()(
  persist(
    (set) => ({
      ...DEFAULTS,
      setFilterType: (filterType) => set({ filterType }),
      setListLimit: (listLimit) => set({ listLimit }),
      setSelectedReportId: (selectedReportId) => set({ selectedReportId }),
      setPreviewMode: (previewMode) => set({ previewMode }),
      reset: () => set(DEFAULTS),
    }),
    {
      name: 'report-ui.v1',
      storage: createJSONStorage(() => localStorage),
    },
  ),
);
