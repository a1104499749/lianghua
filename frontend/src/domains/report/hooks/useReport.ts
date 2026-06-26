/**
 * useReport — 报告 React Query hooks
 *
 * v3.9: 移除手写 reportApi.ts，所有 API 调用走 orval 生成的 raw 函数（P0-10）。
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6 + ADR-005 单一真相源。
 * 对应后端 backend/presentation/api/v1/reports.py
 *
 * 保留的业务逻辑：
 * - 缓存策略（staleTime / gcTime / retry）
 * - 报告生成后失效 ['report','list'] 缓存
 * - useReportHtml 按 reportId 启用，HTML 内容稳定缓存 10min
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  listReportsApiV1ReportListGet,
  getHtmlApiV1ReportReportIdHtmlGet,
  generatePnlApiV1ReportPnlPost,
  generatePositionsApiV1ReportPositionsPost,
  generateTradesApiV1ReportTradesPost,
} from '@infrastructure/api/generated/lianghuaQuantAPI';
import type {
  GeneratePnlReportRequest,
  GeneratePositionReportRequest,
  GenerateTradeReportRequest,
  ListReportsParams,
  ReportHtmlResponse,
  ReportListResponse,
  ReportResponse,
} from '../types';

/** 报告列表 Query */
export function useReportList(params?: ListReportsParams) {
  return useQuery<ReportListResponse>({
    queryKey: ['report', 'list', params?.report_type ?? '', params?.limit ?? 100],
    queryFn: ({ signal }) =>
      listReportsApiV1ReportListGet(
        { report_type: params?.report_type ?? '', limit: params?.limit ?? 100 },
        undefined,
        signal,
      ) as Promise<ReportListResponse>,
    staleTime: 30_000,
    gcTime: 5 * 60_000,
    retry: 1,
  });
}

/** 报告 HTML Query（按需启用） */
export function useReportHtml(reportId: string | null) {
  return useQuery<ReportHtmlResponse>({
    queryKey: ['report', 'html', reportId],
    queryFn: ({ signal }) => {
      if (!reportId) throw new Error('useReportHtml: reportId is null');
      return getHtmlApiV1ReportReportIdHtmlGet(
        reportId,
        undefined,
        signal,
      ) as Promise<ReportHtmlResponse>;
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
  return useMutation<ReportResponse, unknown, GeneratePnlReportRequest>({
    mutationFn: (params) =>
      generatePnlApiV1ReportPnlPost({
        backtest_result: params.backtest_result,
        risk_metrics: params.risk_metrics ?? null,
        benchmark_result: params.benchmark_result ?? null,
        title: params.title ?? 'PnL 损益归因报告',
      }) as Promise<ReportResponse>,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['report', 'list'] });
    },
  });
}

/** 生成持仓报告 Mutation */
export function useGeneratePositionReport() {
  const qc = useQueryClient();
  return useMutation<ReportResponse, unknown, GeneratePositionReportRequest>({
    mutationFn: (params) =>
      generatePositionsApiV1ReportPositionsPost({
        positions: params.positions,
        title: params.title ?? '持仓分析报告',
      }) as Promise<ReportResponse>,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['report', 'list'] });
    },
  });
}

/** 生成交易报告 Mutation */
export function useGenerateTradeReport() {
  const qc = useQueryClient();
  return useMutation<ReportResponse, unknown, GenerateTradeReportRequest>({
    mutationFn: (params) =>
      generateTradesApiV1ReportTradesPost({
        trades: params.trades,
        title: params.title ?? '交易记录报告',
      }) as Promise<ReportResponse>,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['report', 'list'] });
    },
  });
}
