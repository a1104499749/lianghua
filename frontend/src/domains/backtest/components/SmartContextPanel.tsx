/**
 * SmartContextPanel — backtest 领域 Smart Context（接入真实 API）
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §8.4
 *
 * 数据源：useBacktestStore（lastResult，最近一次回测结果）
 *
 * 内容：Backtest Result Panel
 *   - 最近回测结果（策略/总收益/夏普/最大回撤/胜率）
 *   - 月度收益（如果有数据）
 *   - 操作按钮
 *
 * 关键操作：添加到K线叠加 / 重新回测 / 导出报告
 */

import type { SmartContextProps } from '@shared/config/smartContextRegistry';
import { cn } from '@shared/utils/cn';
import { TrendingUp } from 'lucide-react';
import { useMemo } from 'react';
import { useBacktestStore } from '../store/useBacktestStore';
import type { RunBacktestResponse } from '../types';

export const SmartContextPanel: React.FC<SmartContextProps> = ({ symbol, onAction }) => {
  const lastResult = useBacktestStore((s) => s.lastResult);

  // 防御性解析 lastResult（unknown → RunBacktestResponse）
  const result = useMemo<RunBacktestResponse | null>(() => {
    if (!lastResult || typeof lastResult !== 'object') return null;
    return lastResult as RunBacktestResponse;
  }, [lastResult]);

  // 月度收益（pnl_report 中可能存在 monthly_returns 字段）
  const monthlyReturns = useMemo<number[]>(() => {
    if (!result?.pnl_report) return [];
    const r = result.pnl_report as Record<string, unknown>;
    const mr = r.monthly_returns;
    return Array.isArray(mr) ? (mr as number[]) : [];
  }, [result]);

  return (
    <div className="flex h-auto w-full flex-col gap-2 p-2">
      <div className="flex items-center gap-2 rounded-md border border-border bg-deep-space/40 p-2">
        <TrendingUp className="h-4 w-4 text-quantum-green" />
        <div className="flex flex-col">
          <span className="font-display text-xs font-semibold">回测结果</span>
          <span className="font-mono text-[10px] text-text-secondary">{symbol}</span>
        </div>
      </div>

      {/* 关键指标 */}
      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <div className="mb-1 flex items-center justify-between border-b border-border pb-1">
          <span className="font-display text-[10px] font-semibold text-text-secondary">关键指标</span>
          {result && <span className="font-mono text-[9px] text-text-secondary">{result.execution_mode}</span>}
        </div>
        {result ? (
          <dl className="grid grid-cols-2 gap-x-2 gap-y-1 font-mono text-[10px]">
            <MetricRow label="策略" value={result.strategy} />
            <MetricRow
              label="总收益"
              value={`${(result.total_return * 100).toFixed(2)}%`}
              tone={result.total_return >= 0 ? 'up' : 'down'}
            />
            <MetricRow label="夏普" value={result.sharpe.toFixed(2)} />
            <MetricRow label="最大回撤" value={`${(result.max_drawdown * 100).toFixed(2)}%`} tone="down" />
            <MetricRow
              label="胜率"
              value={`${(result.win_rate * 100).toFixed(1)}%`}
              tone={result.win_rate >= 0.5 ? 'up' : 'down'}
            />
            <MetricRow label="交易次数" value={String(result.total_trades)} />
          </dl>
        ) : (
          <div className="py-2 text-center text-[10px] text-text-secondary">暂无数据</div>
        )}
      </section>

      {/* 月度收益 */}
      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <div className="mb-1 flex items-center justify-between border-b border-border pb-1">
          <span className="font-display text-[10px] font-semibold text-text-secondary">月度收益</span>
        </div>
        {monthlyReturns.length > 0 ? (
          <div className="grid grid-cols-6 gap-0.5 font-mono text-[9px]">
            {monthlyReturns.map((m, i) => (
              <div
                key={i}
                className={cn(
                  'flex h-5 items-center justify-center rounded',
                  m >= 0 ? 'bg-up/20 text-up' : 'bg-down/20 text-down',
                )}
              >
                {m >= 0 ? '+' : ''}
                {(m * 100).toFixed(0)}
              </div>
            ))}
          </div>
        ) : (
          <div className="py-2 text-center text-[10px] text-text-secondary">暂无数据</div>
        )}
      </section>

      <div className="flex flex-wrap gap-1.5">
        <button
          type="button"
          onClick={() => onAction?.('add-to-kline-overlay', { symbol, backtestId: result?.strategy })}
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-green/50 hover:text-quantum-green"
        >
          + 叠K线
        </button>
        <button
          type="button"
          onClick={() => onAction?.('rerun-backtest', { symbol })}
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-green/50 hover:text-quantum-green"
        >
          重新回测
        </button>
        <button
          type="button"
          onClick={() => onAction?.('export-report', { symbol })}
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-green/50 hover:text-quantum-green"
        >
          导出报告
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
  <div className="flex items-center justify-between">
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
