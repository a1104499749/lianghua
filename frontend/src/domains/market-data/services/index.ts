/**
 * market-data/services 桶出口
 *
 * 依据 docs/ui/10_渲染架构设计_SmartWorkspace_v3.md §3.1
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §4.2
 *
 * V3 services（无向后兼容）：
 *   - klineApi: K 线数据 API 客户端（GET /api/v1/market-data/kline）
 *
 * 跨领域调用约束（v2 §2.2 ADR-005）：
 *   - portfolio 订单相关 API 已迁移到 domains/portfolio/services/
 *   - market-data 不再直接调用 portfolio API
 */

export type { GetKLineParams, GetKLineResponse, KLineSummary } from './klineApi';
export { klineApi } from './klineApi';
