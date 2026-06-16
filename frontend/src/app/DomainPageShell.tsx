/**
 * DomainPageShell — 7 领域通用占位壳（Phase 4+ 逐步实现）
 *
 * 用途：
 *   - 为 factor / strategy / backtest / portfolio / monitor / report / risk
 *     7 个领域提供统一占位 UI，标注 Phase 进度
 *   - 不写业务逻辑（"不写兼容代码"硬约束）
 *   - 与 v2 文档领域 1:1 对齐
 */

import { QuantumText } from '@shared/components/quantum';
import { Badge } from '@shared/components/ui';
import { getDomainNav } from '@shared/config/domainNav';
import { cn } from '@shared/utils/cn';
import { Construction, Sparkles } from 'lucide-react';

export interface DomainPageShellProps {
  /** 领域 ID（与 @shared/config/domainNav 一致） */
  domainId: string;
  /** 当前阶段（如 "Phase 4 末" / "Phase 5 中"） */
  phase?: string;
  /** 额外说明 */
  extraNote?: string;
  className?: string;
}

export function DomainPageShell({ domainId, phase = '后续阶段', extraNote, className }: DomainPageShellProps) {
  const nav = getDomainNav(domainId);
  const Icon = nav?.icon ?? Sparkles;

  return (
    <div className={cn('flex h-[calc(100vh-88px)] w-full flex-col items-center justify-center gap-4 p-8', className)}>
      <div className="flex h-20 w-20 items-center justify-center rounded-2xl bg-gradient-quantum opacity-80 shadow-glow-purple">
        <Icon className="h-10 w-10 text-white" />
      </div>

      <div className="flex flex-col items-center gap-1">
        <QuantumText as="h1" className="font-display text-3xl font-bold">
          {nav?.label ?? domainId}
        </QuantumText>
        {nav && (
          <p className="font-mono text-xs uppercase tracking-widest text-text-secondary">
            {nav.labelEn} · {nav.userRole}
          </p>
        )}
      </div>

      <p className="max-w-md text-center text-sm text-text-secondary">
        {extraNote ?? nav?.valueProp ?? '该领域页面将在后续 Phase 端到端实现。'}
      </p>

      <Badge variant="outline" className="font-mono text-xs">
        <Construction className="mr-1 h-3 w-3" />
        计划阶段：{phase}
      </Badge>

      <p className="mt-2 font-mono text-[10px] text-text-secondary">
        依据 docs/API架构升级/前端DDD架构与各领域设计-v1.md §4.{domainOrderId(domainId)}
      </p>
    </div>
  );
}

function domainOrderId(id: string): number {
  const order: Record<string, number> = {
    'market-data': 1,
    factor: 2,
    strategy: 3,
    backtest: 4,
    portfolio: 5,
    monitor: 6,
    report: 7,
    risk: 8,
  };
  return order[id] ?? 0;
}

export default DomainPageShell;
