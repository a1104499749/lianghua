/**
 * 策略 领域 API 服务桶出口
 *
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6
 * 所有 API 调用走 @shared/services/apiClient（自动解包 envelope）
 */

export { FactorMarkerProvider, factorScoreToMarker } from './FactorMarkerProvider';
export { StrategyMarkerProvider } from './StrategyMarkerProvider';
export type {
  BatchFactorScoreRequest,
  CorrelationRequest,
  ScanSignalsRequest,
} from './signalApi';
export { signalApi } from './signalApi';
export { strategyApi } from './strategyApi';
