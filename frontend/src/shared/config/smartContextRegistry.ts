/**
 * Smart Context 注册表
 *
 * 依据 docs/ui/10_渲染架构设计_SmartWorkspace_v3.md §7.1
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6
 *
 * v3 关键变更（vs v2）：
 *   - 组件从 domains/{x}/components/ 导入（领域专属）
 *   - 通过 lazy() 实现按需加载
 *   - 注册表统一管理，切换领域时无缝替换
 *
 * Smart Context 组件接口：
 *   interface SmartContextProps {
 *     domain: DomainType;
 *     symbol: string;
 *     onAction?: (action: string, payload?: unknown) => void;
 *   }
 */

import type { DomainType } from '@shared/types/common';
import type { ComponentType } from 'react';
import { lazy } from 'react';

/**
 * Smart Context 组件 props（所有领域统一）
 */
export interface SmartContextProps {
  /** 当前领域 */
  domain: DomainType;
  /** 当前股票代码 */
  symbol: string;
  /** 操作回调 */
  onAction?: (action: string, payload?: unknown) => void;
}

/**
 * Smart Context 描述符
 */
export interface SmartContextDescriptor {
  /** 懒加载组件 */
  component: ComponentType<SmartContextProps>;
  /** 显示标签 */
  label: string;
  /** 需要预加载的 Query Keys 前缀 */
  dataDependencies: string[];
}

/**
 * Smart Context 注册表
 *
 * v3: 组件从 domains/{x}/components/ 导入（领域专属）
 */
const SMART_CONTEXT_REGISTRY: Record<DomainType, SmartContextDescriptor> = {
  'market-data': {
    component: lazy(() => import('@domains/market-data/components/SmartContextPanel')),
    label: 'Stock Detail Card',
    dataDependencies: ['quote'],
  },
  factor: {
    component: lazy(() => import('@domains/factor/components/SmartContextPanel')),
    label: 'Factor Analysis Panel',
    dataDependencies: ['factor'],
  },
  strategy: {
    component: lazy(() => import('@domains/strategy/components/SmartContextPanel')),
    label: 'Strategy Monitor Panel',
    dataDependencies: ['strategy'],
  },
  backtest: {
    component: lazy(() => import('@domains/backtest/components/SmartContextPanel')),
    label: 'Backtest Result Panel',
    dataDependencies: ['backtest'],
  },
  portfolio: {
    component: lazy(() => import('@domains/portfolio/components/SmartContextPanel')),
    label: 'Position Management Panel',
    dataDependencies: ['portfolio'],
  },
  monitor: {
    component: lazy(() => import('@domains/monitor/components/SmartContextPanel')),
    label: 'Alert Dashboard',
    dataDependencies: ['monitor'],
  },
  report: {
    component: lazy(() => import('@domains/report/components/SmartContextPanel')),
    label: 'Report Library',
    dataDependencies: [],
  },
  risk: {
    component: lazy(() => import('@domains/risk/components/SmartContextPanel')),
    label: 'Risk Dashboard',
    dataDependencies: ['risk'],
  },
};

/**
 * 获取指定领域的 Smart Context 描述符
 */
export function getSmartContextComponent(domain: DomainType): SmartContextDescriptor {
  return SMART_CONTEXT_REGISTRY[domain];
}

/**
 * 获取所有领域
 */
export function getAllDomains(): DomainType[] {
  return Object.keys(SMART_CONTEXT_REGISTRY) as DomainType[];
}
