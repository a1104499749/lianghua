/**
 * KLineCollapseBar — K 线折叠/展开控制条
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §5.2
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §4.5
 *
 * 当 K 线区域被折叠时显示此条（report 领域默认折叠）。
 * 点击可展开 K 线区域。
 */

import { cn } from '@shared/utils/cn';
import { ChevronDown, ChevronUp, LineChart } from 'lucide-react';
import type React from 'react';

export interface KLineCollapseBarProps {
  /** 股票代码 */
  symbol?: string;
  /** 是否已折叠 */
  collapsed: boolean;
  /** 切换折叠状态 */
  onToggle: () => void;
  /** 领域名称（显示用） */
  domainLabel?: string;
  className?: string;
}

export const KLineCollapseBar: React.FC<KLineCollapseBarProps> = ({
  symbol,
  collapsed,
  onToggle,
  domainLabel,
  className,
}) => {
  return (
    <div
      className={cn(
        'flex h-auto min-h-[40px] w-full items-center justify-between gap-2 rounded-md border border-border bg-deep-space-2/60 px-3 py-2',
        className,
      )}
    >
      <div className="flex items-center gap-2">
        <LineChart className="h-4 w-4 text-quantum-blue-light" />
        <span className="font-display text-sm font-semibold">
          {domainLabel ?? 'K 线'} {symbol ? `· ${symbol}` : ''}
        </span>
        {collapsed && <span className="font-mono text-[10px] text-text-secondary">已折叠</span>}
      </div>
      <button
        type="button"
        onClick={onToggle}
        className="flex h-auto items-center gap-1 rounded-md px-2 py-1 text-xs text-text-secondary transition-colors hover:bg-white/5 hover:text-text-primary"
        aria-label={collapsed ? '展开 K 线' : '折叠 K 线'}
      >
        {collapsed ? (
          <>
            <ChevronDown className="h-3.5 w-3.5" />
            <span>展开</span>
          </>
        ) : (
          <>
            <ChevronUp className="h-3.5 w-3.5" />
            <span>折叠</span>
          </>
        )}
      </button>
    </div>
  );
};

export default KLineCollapseBar;
