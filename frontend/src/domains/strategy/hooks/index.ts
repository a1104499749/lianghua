/**
 * 策略 领域 hooks 桶出口
 *
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6
 */

export type {
  DivergenceResult,
  DivergenceType,
  ResonanceResult,
  ResonanceType,
} from './useMultiTFFactorScore';
export {
  detectResonance,
  MULTI_TF_PERIODS,
  useMultiTFFactorScore,
} from './useMultiTFFactorScore';
export {
  useAnalyzeCorrelation,
  useBatchFactorScore,
  useFactorScore,
  useScanSignals,
  useSignalHistory,
  useSignalRules,
  useSignalStats,
  useSignalTemplates,
} from './useSignal';
export {
  useGenerateSignals,
  useStrategyBacktest,
  useStrategyList,
} from './useStrategy';
