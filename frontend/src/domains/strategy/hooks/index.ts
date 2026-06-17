/**
 * 策略 领域 hooks 桶出口
 *
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6
 */

export {
  useStrategyList,
  useGenerateSignals,
  useStrategyBacktest,
} from './useStrategy';

export {
  useFactorScore,
  useBatchFactorScore,
  useScanSignals,
  useSignalRules,
  useSignalTemplates,
  useSignalHistory,
  useSignalStats,
  useAnalyzeCorrelation,
} from './useSignal';

export {
  useMultiTFFactorScore,
  detectResonance,
  MULTI_TF_PERIODS,
} from './useMultiTFFactorScore';
export type {
  ResonanceType,
  ResonanceResult,
  DivergenceType,
  DivergenceResult,
} from './useMultiTFFactorScore';
