/**
 * StrategyMonitorPanel — 策略监控面板（LEFT 42%）
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §5.2.1
 * 依据 docs/ui/10_渲染架构设计_SmartWorkspace_v3.md §9.3
 *
 * 4 个子面板（DOM 渲染，非 Canvas）：
 *   - WinRateMatrix（胜率矩阵）
 *   - KeyMetricsCard（关键指标）
 *   - AlertFeed（预警提示）
 *   - RecentSignalsList（最近信号）
 *
 * 数据来源：TanStack Query hooks
 * 更新频率：
 *   - WinRateMatrix: 每 30s
 *   - KeyMetrics: 每 30s
 *   - AlertFeed: 实时（WebSocket push）
 *   - RecentSignals: 实时（WebSocket push）
 */

import { cn } from '@shared/utils/cn';
import { AlertCircle, Bell, TrendingUp } from 'lucide-react';
import type React from 'react';
import { useMemo } from 'react';

export interface StrategyMonitorPanelProps {
  symbol: string;
  className?: string;
}

/**
 * 模拟胜率数据（待后端 strategy.performance 接入后替换）
 */
interface WinRateData {
  bullWinRate: number;
  bearWinRate: number;
  rangeWinRate: number;
}

interface KeyMetrics {
  sharpe: number;
  maxDrawdown: number;
  totalWinRate: number;
  annualReturn: number;
  profitLossRatio: number;
}

interface AlertItem {
  id: string;
  level: 'critical' | 'warning' | 'info';
  text: string;
  time: string;
}

interface SignalItem {
  id: string;
  date: string;
  action: 'BUY' | 'SELL';
  pnl: number;
}

function mockData(symbol: string) {
  let h = 0;
  for (let i = 0; i < symbol.length; i++) h = (h * 31 + symbol.charCodeAt(i)) >>> 0;

  const winRate: WinRateData = {
    bullWinRate: 60 + (h % 20),
    bearWinRate: 35 + (h % 20),
    rangeWinRate: 50 + (h % 20),
  };

  const metrics: KeyMetrics = {
    sharpe: 1 + (h % 200) / 100,
    maxDrawdown: -((h % 200) / 10),
    totalWinRate: 55 + (h % 20),
    annualReturn: 15 + (h % 200) / 10,
    profitLossRatio: 1.5 + (h % 100) / 50,
  };

  const alerts: AlertItem[] = [
    { id: '1', level: 'critical', text: 'MACD金叉信号触发', time: '14:32' },
    { id: '2', level: 'warning', text: 'RSI超买警告 >80', time: '14:28' },
    { id: '3', level: 'info', text: '成交量异常放大', time: '14:25' },
  ];

  const signals: SignalItem[] = [
    { id: '1', date: '06-15', action: 'BUY', pnl: 2.3 },
    { id: '2', date: '06-12', action: 'SELL', pnl: -0.8 },
    { id: '3', date: '06-08', action: 'BUY', pnl: 1.5 },
    { id: '4', date: '06-05', action: 'SELL', pnl: 0.6 },
  ];

  return { winRate, metrics, alerts, signals };
}

export const StrategyMonitorPanel: React.FC<StrategyMonitorPanelProps> = ({ symbol, className }) => {
  const data = useMemo(() => mockData(symbol), [symbol]);

  return (
    <div
      className={cn(
        'flex w-full flex-col gap-1.5 rounded-md border border-border bg-deep-space-2/40 p-1.5',
        className,
      )}
    >
      {/* 标题 */}
      <div className="flex shrink-0 items-center justify-between border-b border-border px-1 py-1">
        <div className="flex items-center gap-1.5">
          <TrendingUp className="h-3 w-3 text-quantum-blue-light" />
          <span className="font-display text-[10px] font-semibold">策略监控</span>
        </div>
        <span className="font-mono text-[9px] text-text-secondary">{symbol}</span>
      </div>

      {/* 子面板A：胜率矩阵（高度由内容决定） */}
      <section className="flex h-auto flex-col gap-0.5 rounded border border-border/50 bg-deep-space/40 p-1.5">
        <span className="font-display text-[9px] font-semibold text-text-secondary">胜率矩阵</span>
        <div className="grid grid-cols-3 gap-1 font-mono text-[10px]">
          <WinRateCell label="多头" value={data.winRate.bullWinRate} bullish />
          <WinRateCell label="空头" value={data.winRate.bearWinRate} bearish />
          <WinRateCell label="震荡" value={data.winRate.rangeWinRate} />
        </div>
      </section>

      {/* 子面板B：关键指标（高度由内容决定） */}
      <section className="flex h-auto flex-col gap-0.5 rounded border border-border/50 bg-deep-space/40 p-1.5">
        <span className="font-display text-[9px] font-semibold text-text-secondary">关键指标</span>
        <dl className="grid grid-cols-2 gap-x-2 gap-y-0.5 font-mono text-[10px]">
          <MetricCell label="Sharpe" value={data.metrics.sharpe.toFixed(2)} />
          <MetricCell label="MaxDD" value={`${data.metrics.maxDrawdown.toFixed(1)}%`} bearish />
          <MetricCell label="总胜率" value={`${data.metrics.totalWinRate.toFixed(1)}%`} />
          <MetricCell label="年化" value={`${data.metrics.annualReturn.toFixed(1)}%`} />
          <MetricCell label="盈亏比" value={data.metrics.profitLossRatio.toFixed(2)} />
        </dl>
      </section>

      {/* 子面板C+D：预警提示 + 最近信号（自然排列，高度由内容决定） */}
      <div className="flex flex-col gap-1.5">
        {/* 预警提示 */}
        <section className="flex h-auto flex-col gap-0.5 rounded border border-border/50 bg-deep-space/40 p-1.5">
          <div className="flex items-center gap-1">
            <Bell className="h-2.5 w-2.5 text-quantum-blue-light" />
            <span className="font-display text-[9px] font-semibold text-text-secondary">预警提示</span>
          </div>
          <ul className="flex flex-col gap-0.5">
            {data.alerts.map((alert) => (
              <li
                key={alert.id}
                className="flex h-auto items-start gap-1 rounded bg-deep-space-2/40 px-1 py-0.5 text-[10px]"
              >
                <AlertCircle
                  className={cn(
                    'mt-0.5 h-2.5 w-2.5 shrink-0',
                    alert.level === 'critical' && 'text-quantum-loss',
                    alert.level === 'warning' && 'text-yellow-500',
                    alert.level === 'info' && 'text-text-secondary',
                  )}
                />
                <span className="flex-1 text-text-primary">{alert.text}</span>
                <span className="shrink-0 font-mono text-[9px] text-text-secondary">{alert.time}</span>
              </li>
            ))}
          </ul>
        </section>

        {/* 最近信号 —— 紧贴预警提示下面，高度由内容决定 */}
        <section className="flex h-auto flex-col gap-0.5 rounded border border-border/50 bg-deep-space/40 p-1.5">
          <span className="font-display text-[9px] font-semibold text-text-secondary">最近信号</span>
          <ul className="flex flex-col gap-0.5">
            {data.signals.map((signal) => (
              <li
                key={signal.id}
                className="flex h-auto items-center justify-between rounded bg-deep-space-2/40 px-1 py-0.5 font-mono text-[10px]"
              >
                <span className="text-text-secondary">{signal.date}</span>
                <span className={cn('font-semibold', signal.action === 'BUY' ? 'color-up' : 'color-down')}>
                  {signal.action}
                </span>
                <span className={cn('tabular-nums', signal.pnl >= 0 ? 'color-up' : 'color-down')}>
                  {signal.pnl >= 0 ? '+' : ''}
                  {signal.pnl.toFixed(1)}%
                </span>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </div>
  );
};

interface WinRateCellProps {
  label: string;
  value: number;
  bullish?: boolean;
  bearish?: boolean;
}

const WinRateCell: React.FC<WinRateCellProps> = ({ label, value, bullish, bearish }) => (
  <div className="flex flex-col items-center rounded bg-deep-space-2/40 px-1 py-0.5">
    <span className="text-[9px] text-text-secondary">{label}</span>
    <span
      className={cn(
        'tabular-nums font-semibold',
        bullish && 'color-up',
        bearish && 'color-down',
        bullish === undefined && bearish === undefined && 'text-yellow-500',
      )}
    >
      {value.toFixed(1)}%
    </span>
  </div>
);

interface MetricCellProps {
  label: string;
  value: string;
  bullish?: boolean;
  bearish?: boolean;
}

const MetricCell: React.FC<MetricCellProps> = ({ label, value, bullish, bearish }) => (
  <div className="flex items-center justify-between">
    <dt className="text-text-secondary">{label}</dt>
    <dd
      className={cn(
        'tabular-nums',
        bullish && 'color-up',
        bearish && 'color-down',
        bullish === undefined && bearish === undefined && 'text-text-primary',
      )}
    >
      {value}
    </dd>
  </div>
);

export default StrategyMonitorPanel;
