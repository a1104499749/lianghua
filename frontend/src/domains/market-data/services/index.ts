/**
 * market-data/services 桶出口
 *
 * 跨领域调用约束（v2 §2.2 ADR-005）：
 *   - market-data → portfolio（订单）走 application 层
 *   - 后端 v2.7 已就绪 portfolio/orders/* + portfolio/status
 *   - 前端通过 portfolioApi.ts 适配，遵守 /api/v1/portfolio/* 路径
 */

export type { GetKLineParams, GetKLineResponse, KLineSummary } from './klineApi';
export { klineApi } from './klineApi';
export type {
  OrderDto,
  OrderSide,
  OrderType,
  PortfolioStatus,
  SubmitOrderRequest,
  SubmitOrderResponse,
} from './portfolioApi';
export { portfolioApi } from './portfolioApi';
