/**
 * SmartContextPanel — strategy 领域 Smart Context（接入真实 API）
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §8.3
 *
 * 数据源：useSignalStats + useSignalHistory（GET /signal/stats, /signal/history）
 *
 * 内容：Strategy Monitor Panel
 *   - 关键指标（规则数/信号总数/已过滤）
 *   - 最近信号 TOP3（时间/方向/代码）
 *   - 操作按钮
 *
 * 关键操作：添加到K线叠加 / 编辑策略 / 订阅告警
 */

import type { SmartContextProps } from '@shared/config/smartContextRegistry';
import { cn } from '@shared/utils/cn';
import { Cog, Loader2 } from 'lucide-react';
import { useMemo } from 'react';
import { useSignalHistory, useSignalStats } from '../hooks';

/** 信号统计响应（后端 /signal/stats 返回结构） */
interface SignalStatsData {
  total: number;
  filtered: number;
  passed: number;
  by_rule: Record<string, number>;
  by_direction: Record<string, number>;
}

/** 单条历史信号（后端 /signal/history 返回元素） */
interface SignalHistoryItem {
  id?: string;
  rule_id?: string;
  code?: string;
  time_key?: string;
  trigger_price?: number;
  direction?: string;
  created_at?: string;
}

export const SmartContextPanel: React.FC<SmartContextProps> = ({ symbol, onAction }) => {
  const { data: statsRaw, isLoading: statsLoading, error: statsError } = useSignalStats();
  const { data: historyRaw, isLoading: historyLoading, error: historyError } = useSignalHistory({
    limit: 3,
  });

  // 信号统计（防御性解析 unknown）
  const stats = useMemo<SignalStatsData | null>(() => {
    if (!statsRaw || typeof statsRaw !== 'object') return null;
    const s = statsRaw as Record<string, unknown>;
    const byRule = (s.by_rule ?? {}) as Record<string, number>;
    const byDirection = (s.by_direction ?? {}) as Record<string, number>;
    return {
      total: (s.total as number) ?? 0,
      filtered: (s.filtered as number) ?? 0,
      passed: (s.passed as number) ?? 0,
      by_rule: byRule,
      by_direction: byDirection,
    };
  }, [statsRaw]);

  // 最近信号 TOP3
  const recentSignals = useMemo<SignalHistoryItem[]>(() => {
    if (!historyRaw || typeof historyRaw !== 'object') return [];
    const d = historyRaw as { signals?: unknown };
    return Array.isArray(d.signals) ? (d.signals as SignalHistoryItem[]) : [];
  }, [historyRaw]);

  const ruleCount = stats ? Object.keys(stats.by_rule).length : 0;
  const isLoading = statsLoading || historyLoading;
  const error = statsError ?? historyError;

  return (
    <div className="flex h-auto w-full flex-col gap-2 p-2">
      <div className="flex items-center gap-2 rounded-md border border-border bg-deep-space/40 p-2">
        <Cog className="h-4 w-4 text-quantum-cyan" />
        <div className="flex flex-col">
          <span className="font-display text-xs font-semibold">策略监控</span>
          <span className="font-mono text-[10px] text-text-secondary">{symbol}</span>
        </div>
      </div>

      {/* 关键指标 */}
      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <div className="mb-1 flex items-center justify-between border-b border-border pb-1">
          <span className="font-display text-[10px] font-semibold text-text-secondary">关键指标</span>
          {isLoading && <Loader2 className="h-3 w-3 animate-spin text-text-secondary" />}
        </div>
        {error ? (
          <div className="py-2 text-center text-[10px] text-down">
            加载失败：{error instanceof Error ? error.message : '未知错误'}
          </div>
        ) : stats ? (
          <dl className="grid grid-cols-3 gap-x-2 gap-y-1 font-mono text-[10px]">
            <MetricRow label="规则数" value={String(ruleCount)} />
            <MetricRow label="信号总数" value={String(stats.total)} />
            <MetricRow label="已过滤" value={String(stats.filtered)} tone="down" />
          </dl>
        ) : (
          <div className="py-2 text-center text-[10px] text-text-secondary">暂无数据</div>
        )}
      </section>

      {/* 最近信号 TOP3 */}
      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <div className="mb-1 flex items-center justify-between border-b border-border pb-1">
          <span className="font-display text-[10px] font-semibold text-text-secondary">最近信号 TOP3</span>
        </div>
        {error ? (
          <div className="py-2 text-center text-[10px] text-down">加载失败</div>
        ) : recentSignals.length > 0 ? (
          <ul className="flex flex-col gap-0.5 font-mono text-[10px]">
            {recentSignals.map((sig, idx) => {
              const isBuy = sig.direction === 'buy';
              const time = sig.created_at ?? sig.time_key ?? '-';
              return (
                <li key={sig.id ?? idx} className="flex items-center justify-between gap-1">
                  <span className="truncate text-text-secondary" title={time}>
                    {time}
                  </span>
                  <span
                    className={cn(
                      'rounded px-1',
                      isBuy ? 'bg-up/20 text-up' : 'bg-down/20 text-down',
                    )}
                  >
                    {sig.direction ?? '-'}
                  </span>
                  <span className="tabular-nums text-text-primary">{sig.code ?? '-'}</span>
                </li>
              );
            })}
          </ul>
        ) : (
          <div className="py-2 text-center text-[10px] text-text-secondary">暂无数据</div>
        )}
      </section>

      <div className="flex flex-wrap gap-1.5">
        <button
          type="button"
          onClick={() => onAction?.('add-to-kline-overlay', { symbol, strategyId: 'ma_cross' })}
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-cyan/50 hover:text-quantum-cyan"
        >
          + 叠K线
        </button>
        <button
          type="button"
          onClick={() => onAction?.('edit-strategy')}
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-cyan/50 hover:text-quantum-cyan"
        >
          编辑策略
        </button>
        <button
          type="button"
          onClick={() => onAction?.('subscribe-alert', { symbol })}
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-cyan/50 hover:text-quantum-cyan"
        >
          订阅告警
        </button>
      </div>
    </div>
  );
};

interface MetricRowProps {
  label: string;
  value: string;
  tone?: 'up' | 'down';
}

const MetricRow: React.FC<MetricRowProps> = ({ label, value, tone }) => (
  <div className="flex flex-col items-center gap-0.5">
    <dt className="text-text-secondary">{label}</dt>
    <dd
      className={cn(
        'tabular-nums',
        tone === 'up' && 'color-up',
        tone === 'down' && 'color-down',
        !tone && 'text-text-primary',
      )}
    >
      {value}
    </dd>
  </div>
);

export default SmartContextPanel;
