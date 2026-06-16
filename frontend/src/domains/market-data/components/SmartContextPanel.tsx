/**
 * SmartContextPanel — market-data 领域 Smart Context
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §8.1
 *
 * 内容：Stock Detail Card
 *   - 实时行情摘要
 *   - 财务摘要
 *   - 关键指标
 *   - 板块归属
 *   - 同行对比
 *
 * 关键操作：
 *   - 添加自选
 *   - 添加对比
 *   - 查看财报
 */

import type { SmartContextProps } from '@shared/config/smartContextRegistry';
import { cn } from '@shared/utils/cn';
import { useMemo } from 'react';

interface StockDetail {
  name: string;
  price: number;
  change: number;
  changePct: number;
  marketCap: number;
  peRatio: number;
  pbRatio: number;
  dividendYield: number;
  sector: string;
  industry: string;
}

function mockStockDetail(symbol: string): StockDetail {
  let h = 0;
  for (let i = 0; i < symbol.length; i++) h = (h * 31 + symbol.charCodeAt(i)) >>> 0;
  const base = (h % 1000) / 10 + 5;
  const change = ((h % 200) - 100) / 100;
  return {
    name: symbol,
    price: base,
    change,
    changePct: (change / base) * 100,
    marketCap: (h % 10000) * 100000000,
    peRatio: (h % 500) / 10 + 5,
    pbRatio: (h % 100) / 10 + 1,
    dividendYield: ((h % 50) / 100) * 5,
    sector: '新能源汽车',
    industry: '电池制造',
  };
}

export const SmartContextPanel: React.FC<SmartContextProps> = ({ symbol, onAction }) => {
  const detail = useMemo(() => mockStockDetail(symbol), [symbol]);
  const isUp = detail.change >= 0;

  return (
    <div className="flex h-auto w-full flex-col gap-2 p-2">
      {/* 股票头部 */}
      <div className="flex items-center justify-between rounded-md border border-border bg-deep-space/40 p-2">
        <div className="flex flex-col">
          <span className="font-display text-sm font-bold">{detail.name}</span>
          <span className="font-mono text-[10px] text-text-secondary">{symbol}</span>
        </div>
        <div className="flex flex-col items-end">
          <span className={cn('font-mono text-lg font-bold tabular-nums', isUp ? 'color-up' : 'color-down')}>
            {detail.price.toFixed(2)}
          </span>
          <span className={cn('font-mono text-[10px] tabular-nums', isUp ? 'color-up' : 'color-down')}>
            {isUp ? '+' : ''}
            {detail.change.toFixed(2)} ({isUp ? '+' : ''}
            {detail.changePct.toFixed(2)}%)
          </span>
        </div>
      </div>

      {/* 关键指标 */}
      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <h3 className="mb-1.5 font-display text-[10px] font-semibold text-text-secondary">关键指标</h3>
        <dl className="grid grid-cols-2 gap-x-2 gap-y-1 font-mono text-[10px]">
          <MetricRow label="市值" value={`${(detail.marketCap / 100000000).toFixed(0)}亿`} />
          <MetricRow label="市盈率" value={detail.peRatio.toFixed(1)} />
          <MetricRow label="市净率" value={detail.pbRatio.toFixed(2)} />
          <MetricRow label="股息率" value={`${detail.dividendYield.toFixed(2)}%`} />
        </dl>
      </section>

      {/* 板块归属 */}
      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <h3 className="mb-1.5 font-display text-[10px] font-semibold text-text-secondary">板块归属</h3>
        <dl className="flex flex-col gap-1 font-mono text-[10px]">
          <MetricRow label="所属板块" value={detail.sector} />
          <MetricRow label="所属行业" value={detail.industry} />
        </dl>
      </section>

      {/* 操作按钮 */}
      <div className="flex flex-wrap gap-1.5">
        <button
          type="button"
          onClick={() => onAction?.('add-to-watchlist', symbol)}
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-blue/50 hover:text-quantum-blue-light"
        >
          + 添加自选
        </button>
        <button
          type="button"
          onClick={() => onAction?.('add-to-compare', symbol)}
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-blue/50 hover:text-quantum-blue-light"
        >
          + 添加对比
        </button>
        <button
          type="button"
          onClick={() => onAction?.('view-financial-report', symbol)}
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-blue/50 hover:text-quantum-blue-light"
        >
          查看财报
        </button>
      </div>
    </div>
  );
};

interface MetricRowProps {
  label: string;
  value: string;
}

const MetricRow: React.FC<MetricRowProps> = ({ label, value }) => (
  <div className="flex items-center justify-between">
    <dt className="text-text-secondary">{label}</dt>
    <dd className="tabular-nums text-text-primary">{value}</dd>
  </div>
);

export default SmartContextPanel;
