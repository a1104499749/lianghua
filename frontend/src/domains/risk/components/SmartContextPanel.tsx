/**
 * SmartContextPanel — risk 领域 Smart Context（接入真实 API）
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §8.8
 *
 * 内容：Risk Dashboard
 *   - 风控配置概览（止损/止盈/回撤/集中度）
 *   - 风险预警（评估结果：夏普/回撤/波动率）
 *   - 操作按钮
 *
 * 关键操作：添加到K线叠加 / 设置止损 / 触发告警
 */

import type { SmartContextProps } from '@shared/config/smartContextRegistry';
import { cn } from '@shared/utils/cn';
import { Loader2, ShieldAlert } from 'lucide-react';
import { useEvaluateRiskMetrics, useRiskProfile } from '../hooks';

export const SmartContextPanel: React.FC<SmartContextProps> = ({ symbol, onAction }) => {
  const { data: profile, isLoading: profileLoading, error: profileError } = useRiskProfile();
  const evaluateMut = useEvaluateRiskMetrics();
  const metrics = evaluateMut.data;

  return (
    <div className="flex h-auto w-full flex-col gap-2 p-2">
      <div className="flex items-center gap-2 rounded-md border border-border bg-deep-space/40 p-2">
        <ShieldAlert className="h-4 w-4 text-quantum-loss" />
        <div className="flex flex-col">
          <span className="font-display text-xs font-semibold">风险仪表盘</span>
          <span className="font-mono text-[10px] text-text-secondary">{symbol}</span>
        </div>
      </div>

      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <div className="mb-1 flex items-center justify-between border-b border-border pb-1">
          <span className="font-display text-[10px] font-semibold text-text-secondary">风控配置</span>
          {profileLoading && <Loader2 className="h-3 w-3 animate-spin text-text-secondary" />}
        </div>
        {profileError ? (
          <div className="py-2 text-center text-[10px] text-down">
            加载失败：{profileError instanceof Error ? profileError.message : '未知错误'}
          </div>
        ) : profile ? (
          <dl className="grid grid-cols-2 gap-x-2 gap-y-1 font-mono text-[10px]">
            <MetricRow label="止损" value={`${(profile.stop_loss.pct * 100).toFixed(1)}%`} tone="down" />
            <MetricRow label="止盈" value={`${(profile.take_profit.pct * 100).toFixed(1)}%`} tone="up" />
            <MetricRow
              label="最大回撤"
              value={`${(profile.drawdown.max_drawdown_pct * 100).toFixed(1)}%`}
              tone="down"
            />
            <MetricRow
              label="单仓上限"
              value={`${(profile.concentration.max_single_position * 100).toFixed(1)}%`}
            />
          </dl>
        ) : (
          <div className="py-2 text-center text-[10px] text-text-secondary">暂无数据</div>
        )}
      </section>

      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <div className="mb-1 flex items-center justify-between border-b border-border pb-1">
          <span className="font-display text-[10px] font-semibold text-text-secondary">风险预警</span>
          {evaluateMut.isPending && <Loader2 className="h-3 w-3 animate-spin text-text-secondary" />}
        </div>
        {evaluateMut.isError ? (
          <div className="py-2 text-center text-[10px] text-down">
            评估失败：{evaluateMut.error instanceof Error ? evaluateMut.error.message : '未知错误'}
          </div>
        ) : metrics ? (
          <dl className="grid grid-cols-2 gap-x-2 gap-y-1 font-mono text-[10px]">
            <MetricRow
              label="夏普比率"
              value={metrics.sharpe != null ? metrics.sharpe.toFixed(2) : '--'}
            />
            <MetricRow
              label="最大回撤"
              value={metrics.max_drawdown != null ? `${(metrics.max_drawdown * 100).toFixed(2)}%` : '--'}
              tone="down"
            />
            <MetricRow
              label="波动率"
              value={metrics.volatility != null ? `${(metrics.volatility * 100).toFixed(2)}%` : '--'}
              tone="down"
            />
            <MetricRow
              label="VaR(95%)"
              value={metrics.var_95 != null ? `${(metrics.var_95 * 100).toFixed(2)}%` : '--'}
              tone="down"
            />
          </dl>
        ) : (
          <div className="py-2 text-center text-[10px] text-text-secondary">暂无评估结果</div>
        )}
      </section>

      <div className="flex flex-wrap gap-1.5">
        <button
          type="button"
          onClick={() => onAction?.('add-to-kline-overlay', { symbol, risk: true })}
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-loss/50 hover:text-quantum-loss"
        >
          + 叠K线
        </button>
        <button
          type="button"
          onClick={() => onAction?.('set-stop-loss', { symbol })}
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-loss/50 hover:text-quantum-loss"
        >
          设置止损
        </button>
        <button
          type="button"
          onClick={() => onAction?.('trigger-alert', { symbol })}
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-loss/50 hover:text-quantum-loss"
        >
          触发告警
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
