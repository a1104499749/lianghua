/**
 * useReport — 报告 React Query hooks
 *
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6
 * 对应后端 backend/presentation/api/v1/reports.py
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { reportApi, type ListReportsParams } from '../services/reportApi';
import type {
  GeneratePnlReportRequest,
  GeneratePositionReportRequest,
  GenerateTradeReportRequest,
} from '../types';

/** 报告列表 Query */
export function useReportList(params?: ListReportsParams) {
  return useQuery({
    queryKey: ['report', 'list', params?.report_type ?? '', params?.limit ?? 100],
    queryFn: () => reportApi.listReports(params),
    staleTime: 30_000,
    gcTime: 5 * 60_000,
    retry: 1,
  });
}

/** 报告 HTML Query（按需启用） */
export function useReportHtml(reportId: string | null) {
  return useQuery({
    queryKey: ['report', 'html', reportId],
    queryFn: () => {
      if (!reportId) throw new Error('useReportHtml: reportId is null');
      return reportApi.getReportHtml(reportId);
    },
    enabled: !!reportId,
    staleTime: 10 * 60_000, // HTML 内容稳定
    gcTime: 30 * 60_000,
    retry: 1,
  });
}

/** 生成 PnL 报告 Mutation */
export function useGeneratePnlReport() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (params: GeneratePnlReportRequest) => reportApi.generatePnl(params),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['report', 'list'] });
    },
  });
}

/** 生成持仓报告 Mutation */
export function useGeneratePositionReport() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (params: GeneratePositionReportRequest) => reportApi.generatePositions(params),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['report', 'list'] });
    },
  });
}

/** 生成交易报告 Mutation */
export function useGenerateTradeReport() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (params: GenerateTradeReportRequest) => reportApi.generateTrades(params),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['report', 'list'] });
    },
  });
}
