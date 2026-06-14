/**
 * 因子系统 - 信号订阅 Service
 * 对应后端 /api/events/subscriptions、/api/events/subscribe
 */

import apiClient from './apiClient';
import type {
  CreateSubscriptionRequest,
  ListSubscriptionsResponse,
  SignalSubscription,
} from '../types/subscription';

export const subscriptionService = {
  /** 列出所有订阅 */
  list: (): Promise<ListSubscriptionsResponse> =>
    apiClient.get('/api/events/subscriptions'),

  /** 新增订阅（如果已存在则更新） */
  create: (req: CreateSubscriptionRequest): Promise<{
    subscription_id: number;
    params_hash: string;
    message: string;
  }> => apiClient.post('/api/events/subscribe', {
    code: req.code,
    kline_type: req.kline_type,
    feature_id: req.feature_id,
    sub_type: req.sub_type,
    params: req.params,
    direction: req.direction || 'both',
    alert_enabled: req.alert_enabled !== false,
  }),

  /** 取消订阅（软删除 enabled=0） */
  remove: (subId: number): Promise<{ id: number; message: string }> =>
    apiClient.delete(`/api/events/subscribe/${subId}`),

  /** 批量保存（用于 SignalSubscriptionPanel 的"保存配置"按钮） */
  /** 注意：当前后端只有 create / remove，可先循环调用 */
  saveAll: async (
    code: string,
    kline_type: string,
    items: Array<Omit<CreateSubscriptionRequest, 'code' | 'kline_type'>>
  ): Promise<SignalSubscription[]> => {
    const results: SignalSubscription[] = [];
    for (const it of items) {
      try {
        await subscriptionService.create({
          code,
          kline_type: kline_type as never,
          ...it,
        });
      } catch (e) {
        // ignore
        console.error('saveAll error', e);
      }
    }
    return results;
  },
};
