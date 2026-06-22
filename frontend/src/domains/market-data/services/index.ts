/**
 * market-data/services 桶出口
 *
 * v3.0 重构：
 * - 移除手写 klineApi.ts，所有 REST 调用统一使用 orval 生成的
 *   `@shared/infrastructure/api/generated/lianghuaQuantAPI`。
 * - 保留领域服务（RealtimeTickAggregator），封装纯领域逻辑。
 */

export { realtimeTickAggregator, RealtimeTickAggregator } from './realtimeTickAggregator';
