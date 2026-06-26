/**
 * FeatureContent 注册表
 *
 * 依据 docs/ui/10_渲染架构设计_SmartWorkspace_v3.md §7.3
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §5.3
 *
 * v3 关键变更（vs v2）：
 *   - 组件从 domains/{x}/components/ 导入（领域专属）
 *   - 通过 lazy() 实现按需加载
 *   - 注册表统一管理，切换领域时无缝替换
 *
 * FeatureContent 组件接口：
 *   interface FeatureContentProps {
 *     domain: DomainType;
 *     symbol: string;
 *   }
 */

import type { DomainType } from '@shared/types/common';
import type { ComponentType } from 'react';
import { lazy } from 'react';

/**
 * FeatureContent 组件 props（所有领域统一）
 */
export interface FeatureContentProps {
  /** 当前领域 */
  domain: DomainType;
  /** 当前股票代码 */
  symbol: string;
  /** 策略信号 overlay 回调（仅 strategy 领域使用，其他领域可忽略） */
  onOverlayChange?: (name: string, signals: Record<string, number> | null) => void;
}

/**
 * FeatureContent 注册表
 *
 * v3: 组件从 domains/{x}/components/ 导入（领域专属）
 */
const FEATURE_CONTENT_REGISTRY: Record<DomainType, ComponentType<FeatureContentProps>> = {
  'market-data': lazy(() => import('@domains/market-data/components/FeatureContent')),
  factor: lazy(() => import('@domains/factor/components/FeatureContent')),
  strategy: lazy(() => import('@domains/strategy/components/FeatureContent')),
  backtest: lazy(() => import('@domains/backtest/components/FeatureContent')),
  // v3.9（P1-2）：portfolio FeatureContent 已删除（与 SmartContextPanel 重复实现 HoldingsTab/TradesTab），
  // 重定向到 SmartContextPanel（实际使用的组件）
  portfolio: lazy(() => import('@domains/portfolio/components/SmartContextPanel')) as unknown as ComponentType<FeatureContentProps>,
  monitor: lazy(() => import('@domains/monitor/components/FeatureContent')),
  report: lazy(() => import('@domains/report/components/FeatureContent')),
  risk: lazy(() => import('@domains/risk/components/FeatureContent')),
};

/**
 * 获取指定领域的 FeatureContent 组件
 */
export function getFeatureContentComponent(domain: DomainType): ComponentType<FeatureContentProps> {
  return FEATURE_CONTENT_REGISTRY[domain];
}
