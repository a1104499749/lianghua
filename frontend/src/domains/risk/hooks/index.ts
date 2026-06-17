/**
 * 风险 领域 hooks 桶出口
 *
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6
 */

export {
  useRiskProfile,
  useUpdateRiskProfile,
  useCheckEntry,
  useCheckExit,
  useCheckConcentration,
  useCheckDrawdown,
  useEvaluateRiskMetrics,
} from './useRisk';
