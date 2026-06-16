/**
 * portfolio 服务的 market-data 领域适配器
 *
 * 依据 docs/API架构升级/后端DDD重构迁移计划-v2.md §3
 *   - 跨领域调用通过 application 层
 *   - market-data 页面右侧"快速交易"是对 portfolio 的最简前端集成
 *
 * 严格按 v2 文档硬约束：
 *   - 必须使用 /api/v1/portfolio/* 路径
 *   - 不绕过 application 层直接调 domain
 *   - Pydantic v2 风格（前端只看响应字段）
 */
import { apiClient } from '@shared/services/apiClient';

export type OrderSide = 'buy' | 'sell';
export type OrderType = 'market' | 'limit' | 'stop';

export interface SubmitOrderRequest {
  code: string;
  side: OrderSide;
  shares: number;
  price: number;
  order_type?: OrderType;
  time_key?: string;
}

export interface SubmitOrderResponse {
  order_id: string;
  status: 'submitted' | 'rejected' | 'pending';
  risk_action: 'hold' | 'reduce' | 'stop_new' | 'stop_all' | string;
  reason: string;
  filled_shares?: number;
  rejected_reason?: string;
}

export interface OrderDto {
  order_id: string;
  code: string;
  side: OrderSide;
  shares: number;
  filled_shares: number;
  price: number;
  avg_filled_price: number;
  status: string;
  time_key: string;
  reject_reason?: string;
}

export interface PortfolioStatus {
  cash_available: number;
  cash_frozen: number;
  cash_total: number;
  position_count: number;
  market_value: number;
  total_value: number;
  realized_pnl: number;
  unrealized_pnl: number;
  total_pnl: number;
}

export const portfolioApi = {
  /** POST /api/v1/portfolio/orders/submit */
  async submitOrder(req: SubmitOrderRequest): Promise<SubmitOrderResponse> {
    return apiClient.post<SubmitOrderResponse>(`/api/v1/portfolio/orders/submit`, req);
  },

  /** POST /api/v1/portfolio/orders/execute */
  async executeOrder(orderId: string, currentPrice: number, currentDate: string, isShanghai = true) {
    return apiClient.post(`/api/v1/portfolio/orders/execute`, {
      order_id: orderId,
      current_price: currentPrice,
      current_date: currentDate,
      is_shanghai: isShanghai,
    });
  },

  /** GET /api/v1/portfolio/orders */
  async listOrders(params?: { code?: string; status?: string; limit?: number }): Promise<{
    orders: OrderDto[];
    count: number;
  }> {
    return apiClient.get(`/api/v1/portfolio/orders`, { params });
  },

  /** GET /api/v1/portfolio/trades */
  async listTrades(params?: { code?: string; limit?: number }) {
    return apiClient.get(`/api/v1/portfolio/trades`, { params });
  },

  /** GET /api/v1/portfolio/status */
  async getStatus(): Promise<PortfolioStatus> {
    return apiClient.get<PortfolioStatus>(`/api/v1/portfolio/status`);
  },
};
