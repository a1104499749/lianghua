/**
 * klineMarkers BFF — K 线 markers 后端聚合封装
 *
 * 依据 docs/ui/10_渲染架构设计_SmartWorkspace_v3.md §6.2 + §8.1
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §4.4 方案 A
 *
 * 后端 BFF 聚合接口：
 *   GET /api/v1/market_data/kline/{code}/markers?sources=factor,strategy,...
 *
 * 后端 applications/kline/services.py 编排 6 个领域：
 *   - domains/factor/services.py.get_markers()
 *   - domains/portfolio/services.py.get_markers()
 *   - domains/risk/services.py.get_markers()
 *   - domains/backtest/services.py.get_markers()
 *   - domains/strategy/services.py.get_signals()
 *   - domains/alert/services.py.get_alerts()
 *
 * 前端不跨领域 import，DDD 合规。
 */

import { apiClient } from '@shared/services/apiClient';
import type { KLineMarker, MarkerSource } from '@shared/types/kline';

/**
 * BFF 聚合请求参数
 */
export interface KLineMarkersBFFParams {
  /** 股票代码 */
  symbol: string;
  /** 需要聚合的来源列表 */
  sources: MarkerSource[];
  /** 时间范围（默认 1Y） */
  timeRange?: '1M' | '3M' | '6M' | '1Y' | '3Y' | 'ALL';
}

/**
 * BFF 聚合响应
 */
export interface KLineMarkersBFFResponse {
  /** 聚合后的 markers */
  markers: KLineMarker[];
  /** 各来源的 marker 数量统计 */
  counts: Partial<Record<MarkerSource, number>>;
  /** 服务器处理耗时（ms） */
  durationMs: number;
}

/**
 * K 线 markers BFF 聚合客户端
 *
 * 对应后端 applications/kline/services.py::KLineMarkerApplicationService
 */
export class KLineMarkersBFF {
  /**
   * 聚合多个领域的 markers
   *
   * @param params 请求参数
   * @returns 聚合后的 markers
   */
  static async aggregate(params: KLineMarkersBFFParams): Promise<KLineMarker[]> {
    const { symbol, sources, timeRange = '1Y' } = params;
    if (sources.length === 0) return [];

    const data = await apiClient.get<KLineMarker[]>(`/api/v1/market_data/kline/${encodeURIComponent(symbol)}/markers`, {
      params: {
        sources: sources.join(','),
        time_range: timeRange,
      },
    });
    return data;
  }

  /**
   * 聚合并返回详细统计信息
   */
  static async aggregateWithStats(params: KLineMarkersBFFParams): Promise<KLineMarkersBFFResponse> {
    const markers = await KLineMarkersBFF.aggregate(params);

    const counts: Partial<Record<MarkerSource, number>> = {};
    for (const m of markers) {
      counts[m.source] = (counts[m.source] ?? 0) + 1;
    }

    return {
      markers,
      counts,
      durationMs: 0, // 由后端填充，前端默认 0
    };
  }
}
