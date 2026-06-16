/**
 * KLineSection — 通用 K 线区域外壳（8 领域共用）
 *
 * 依据 docs/ui/10_渲染架构设计_SmartWorkspace_v3.md §4.2 + §9
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §4.2
 *
 * 职责：
 *   - 提供折叠/展开控制（按领域独立）
 *   - 提供自适应高度容器
 *   - 不包含任何业务逻辑（纯 UI 外壳）
 *
 * 子内容（KLineChartArea 等）通过 children 传入。
 * 折叠状态从 useKLineLayoutStore 读取（按领域独立）。
 */

import { useKLineLayoutStore } from '@shared/store/useKLineLayoutStore';
import type { DomainType } from '@shared/types/common';
import { cn } from '@shared/utils/cn';
import type React from 'react';
import { KLineCollapseBar } from './KLineCollapseBar';

export interface KLineSectionProps {
  /** 当前领域（决定折叠状态） */
  domain: DomainType;
  /** 股票代码 */
  symbol?: string;
  /** 领域显示名称 */
  domainLabel?: string;
  /** K 线内容（展开时显示） */
  children: React.ReactNode;
  /** 自定义类名 */
  className?: string;
  /** 最小高度（默认 300px） */
  minHeight?: number;
}

export const KLineSection: React.FC<KLineSectionProps> = ({
  domain,
  symbol,
  domainLabel,
  children,
  className,
  minHeight = 300,
}) => {
  const collapsed = useKLineLayoutStore((s) => s.collapsedByDomain[domain]);
  const toggleCollapsed = useKLineLayoutStore((s) => s.toggleCollapsed);

  if (collapsed) {
    return (
      <KLineCollapseBar
        symbol={symbol}
        collapsed={collapsed}
        onToggle={() => toggleCollapsed(domain)}
        domainLabel={domainLabel}
        className={className}
      />
    );
  }

  return (
    <div
      className={cn(
        'flex h-auto min-h-0 w-full flex-col overflow-hidden rounded-md border border-border bg-deep-space-2/40',
        className,
      )}
      style={{ minHeight }}
    >
      {/* 折叠控制条（顶部） */}
      <div className="flex shrink-0 items-center justify-between border-b border-border px-3 py-1.5">
        <span className="font-display text-xs font-semibold text-text-secondary">
          {domainLabel ?? 'K 线'} {symbol ? `· ${symbol}` : ''}
        </span>
        <button
          type="button"
          onClick={() => toggleCollapsed(domain)}
          className="rounded px-2 py-0.5 text-[10px] text-text-secondary transition-colors hover:bg-white/5 hover:text-text-primary"
        >
          折叠
        </button>
      </div>

      {/* K 线内容 */}
      <div className="flex min-h-0 flex-1 flex-col">{children}</div>
    </div>
  );
};

export default KLineSection;
