/**
 * KLineResponse - K线查询响应的领域类型。
 *
 * 与后端 UnifiedKLineResponse.to_dict() 对齐，供 UI 层消费。
 * 该类型独立于 orval 生成类型，避免后端 schema 变更时直接污染领域层。
 */

import type { KLineDataPoint } from './KLineDataPoint';

export interface KLineConflictReport {
  errors: string[];
  warnings: string[];
  mismatched_rows: number;
}

export interface KLineMeta {
  source?: string;
  cached?: boolean;
  fetched_at?: string;
  [key: string]: unknown;
}

export interface KLineResponse {
  code: string;
  kline_type: string;
  rows: KLineDataPoint[];
  count: number;
  truncated: boolean;
  requested_count: number;
  elapsed_ms: number;
  conflict: KLineConflictReport | null;
  supported_factors: string[];
  kline_meta: KLineMeta;
  totalAvailable?: number; // 缓存在 SQLite 中的总条数
}
