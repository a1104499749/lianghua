/**
 * SmartContextPanel — market-data 领域 Smart Context（接入真实 API）
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §8.1
 *
 * 数据源：useKLineQuery（market-data 无 quote.detail API，使用 K 线摘要）
 *
 * 内容：Stock Detail Card
 *   - 股票基本信息（代码/名称）
 *   - K 线摘要（最新价/涨跌/涨跌幅/成交量）
 *   - 关键指标（开盘/最高/最低）
 *
 * 关键操作：
 *   - 添加自选
 *   - 添加对比
 *   - 查看财报
 */

import type { SmartContextProps } from '@shared/config/smartContextRegistry';
import { cn } from '@shared/utils/cn';
import { LineChart, Loader2 } from 'lucide-react';
import { useMemo } from 'react';
import { useKLineQuery } from '../hooks';
import { useKLineDataStore } from '../store/useKLineDataStore';
import { KLineDataActions } from './KLineDataActions';

export const SmartContextPanel: React.FC<SmartContextProps> = ({ symbol, onAction }) => {
  const period = useKLineDataStore((s) => s.currentPeriod);
  // 拉取最近 5 根 K 线，用末两根计算涨跌
  const { data, isLoading, error } = useKLineQuery(symbol ? { code: symbol, kline_type: 'K_DAY', count: 5 } : null);

  const summary = useMemo(() => {
    const rows = data?.rows;
    if (!rows || rows.length === 0) return null;
    const latest = rows[rows.length - 1];
    const prev = rows.length > 1 ? rows[rows.length - 2] : null;
    const prevClose = prev?.close ?? latest.open;
    const change = latest.close - prevClose;
    const changePct = prevClose !== 0 ? (change / prevClose) * 100 : 0;
    return { latest, change, changePct };
  }, [data]);

  const isUp = (summary?.change ?? 0) >= 0;

  return (
    <div className="flex h-auto w-full flex-col gap-2 p-2">
      {/* 股票头部 */}
      <div className="flex items-center gap-2 rounded-md border border-border bg-deep-space/40 p-2">
        <LineChart className="h-4 w-4 text-quantum-blue" />
        <div className="flex flex-1 flex-col">
          <span className="font-display text-xs font-semibold">行情摘要</span>
          <span className="font-mono text-[10px] text-text-secondary">{symbol}</span>
        </div>
        {summary && (
          <div className="flex flex-col items-end">
            <span className={cn('font-mono text-sm font-bold tabular-nums', isUp ? 'color-up' : 'color-down')}>
              {summary.latest.close.toFixed(2)}
            </span>
            <span className={cn('font-mono text-[10px] tabular-nums', isUp ? 'color-up' : 'color-down')}>
              {isUp ? '+' : ''}
              {summary.change.toFixed(2)} ({isUp ? '+' : ''}
              {summary.changePct.toFixed(2)}%)
            </span>
          </div>
        )}
      </div>

      {/* K 线摘要 */}
      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <div className="mb-1 flex items-center justify-between border-b border-border pb-1">
          <span className="font-display text-[10px] font-semibold text-text-secondary">K 线摘要</span>
          {isLoading && <Loader2 className="h-3 w-3 animate-spin text-text-secondary" />}
        </div>
        {error ? (
          <div className="py-2 text-center text-[10px] text-down">
            加载失败：{error instanceof Error ? error.message : '未知错误'}
          </div>
        ) : summary ? (
          <dl className="grid grid-cols-2 gap-x-2 gap-y-1 font-mono text-[10px]">
            <MetricRow label="最新价" value={summary.latest.close.toFixed(2)} tone={isUp ? 'up' : 'down'} />
            <MetricRow
              label="涨跌"
              value={`${isUp ? '+' : ''}${summary.change.toFixed(2)}`}
              tone={isUp ? 'up' : 'down'}
            />
            <MetricRow
              label="涨跌幅"
              value={`${isUp ? '+' : ''}${summary.changePct.toFixed(2)}%`}
              tone={isUp ? 'up' : 'down'}
            />
            <MetricRow label="成交量" value={summary.latest.volume.toLocaleString()} />
          </dl>
        ) : (
          <div className="py-2 text-center text-[10px] text-text-secondary">暂无数据</div>
        )}
      </section>

      {/* 关键指标 */}
      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <div className="mb-1 flex items-center justify-between border-b border-border pb-1">
          <span className="font-display text-[10px] font-semibold text-text-secondary">关键指标</span>
        </div>
        {error ? (
          <div className="py-2 text-center text-[10px] text-down">加载失败</div>
        ) : summary ? (
          <dl className="grid grid-cols-2 gap-x-2 gap-y-1 font-mono text-[10px]">
            <MetricRow label="开盘" value={summary.latest.open.toFixed(2)} />
            <MetricRow label="最高" value={summary.latest.high.toFixed(2)} />
            <MetricRow label="最低" value={summary.latest.low.toFixed(2)} />
            <MetricRow label="周期" value={data?.kline_type ?? '-'} />
          </dl>
        ) : (
          <div className="py-2 text-center text-[10px] text-text-secondary">暂无数据</div>
        )}
      </section>

      {/* 操作按钮 */}
      <div className="flex flex-wrap gap-1.5">
        <button
          type="button"
          onClick={() => onAction?.('add-to-watchlist', { symbol })}
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-blue/50 hover:text-quantum-blue-light"
        >
          + 添加自选
        </button>
        <button
          type="button"
          onClick={() => onAction?.('add-to-compare', { symbol })}
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-blue/50 hover:text-quantum-blue-light"
        >
          + 添加对比
        </button>
        <button
          type="button"
          onClick={() => onAction?.('view-financial-report', { symbol })}
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-blue/50 hover:text-quantum-blue-light"
        >
          查看财报
        </button>
      </div>

      {/* K 线/因子数据管理 */}
      {symbol && <KLineDataActions symbol={symbol} period={period} />}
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
