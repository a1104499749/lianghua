/**
 * 策略 领域 services 桶出口
 *
 * v3.9: 手写 API 客户端（strategyApi.ts / signalApi.ts）已删除，统一走 orval 生成产物。
 * 本文件仅保留非 API 的图表 marker provider 导出（供 KLineChartContainer 使用）。
 *
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6 + ADR-005 单一真相源。
 */

export { FactorMarkerProvider, factorScoreToMarker } from './FactorMarkerProvider';
export { StrategyMarkerProvider } from './StrategyMarkerProvider';
