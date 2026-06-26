/**
 * 因子 领域 hooks 桶出口
 *
 * v3.9: 移除 factorApi 手写 service，hooks 直接走 orval raw 函数（P0-10）。
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6
 */

export {
  useBestFactors,
  useFactorEvaluate,
  useFactorFullEvaluation,
  useFactorList,
  useNameFactor,
  useFactorCorrelation,
} from './useFactor';
