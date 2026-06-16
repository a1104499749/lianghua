/**
 * MarketDataPage — 领域①"市场洞察"页面（端到端）
 *
 * 依据 docs/ui/06_UI设计方案_Quant_Terminal_Pro.md §5.1
 *   - WatchlistPanel (左) + ChartPanel (中) + OrderPanel (右) 三栏布局
 *   - 顶部 Hero 区：大标题 + 领域描述 + 市场概览
 *
 * 集成：
 *   - useWatchlistStore: 选股 + 持久化
 *   - ChartPanel: K线图 + 摘要
 *   - OrderPanel: 快速下单
 */

import { QuantumText } from '@shared/components/quantum';
import { Badge } from '@shared/components/ui';
import { cn } from '@shared/utils/cn';
import { Database, LineChart, TrendingUp, Zap } from 'lucide-react';
import { ChartPanel } from '../components/ChartPanel';
import { OrderPanel } from '../components/OrderPanel';
import { WatchlistPanel } from '../components/WatchlistPanel';
import { useWatchlistStore } from '../store/useWatchlistStore';

export interface MarketDataPageProps {
  className?: string;
}

export function MarketDataPage({ className }: MarketDataPageProps) {
  const selectedCode = useWatchlistStore((s) => s.selectedCode);

  return (
    <div className={cn('flex h-[calc(100vh-88px)] w-full flex-col gap-3 p-3', className)}>
      {/* Hero Section */}
      <header className="flex shrink-0 flex-col gap-3 rounded-lg border border-border bg-gradient-dark p-4 md:flex-row md:items-center md:justify-between">
        <div className="flex items-start gap-3">
          <div className="flex h-12 w-12 items-center justify-center rounded-md bg-gradient-quantum">
            <LineChart className="h-6 w-6 text-white" />
          </div>
          <div className="flex flex-col gap-0.5">
            <div className="flex items-center gap-2">
              <QuantumText as="h1" className="font-display text-2xl font-bold">
                Market Insight
              </QuantumText>
              <Badge variant="outline" className="font-mono text-[10px]">
                📊 Insight Hub
              </Badge>
            </div>
            <p className="text-xs text-text-secondary">快速理解市场在发生什么 · 实时行情、多周期 K 线、即时下单</p>
          </div>
        </div>

        {/* Market overview mini-stats */}
        <div className="flex flex-wrap items-center gap-3 font-mono text-xs">
          <StatChip icon={<TrendingUp className="h-3.5 w-3.5 text-quantum-growth" />} label="上涨" value="2,841" />
          <StatChip
            icon={<TrendingUp className="h-3.5 w-3.5 rotate-180 text-quantum-loss" />}
            label="下跌"
            value="1,256"
          />
          <StatChip icon={<Database className="h-3.5 w-3.5 text-quantum-blue-light" />} label="成交" value="¥8,432亿" />
          <StatChip icon={<Zap className="h-3.5 w-3.5 text-yellow-500" />} label="涨停" value="47" />
        </div>
      </header>

      {/* Three-column workspace */}
      <div className="grid min-h-0 flex-1 grid-cols-12 gap-3">
        <div className="col-span-12 md:col-span-3 lg:col-span-2">
          <WatchlistPanel />
        </div>
        <div className="col-span-12 md:col-span-6 lg:col-span-7">
          {selectedCode ? <ChartPanel key={selectedCode} code={selectedCode} /> : <EmptyChartState />}
        </div>
        <div className="col-span-12 md:col-span-3 lg:col-span-3">
          <OrderPanel />
        </div>
      </div>
    </div>
  );
}

function StatChip({ icon, label, value }: { icon: React.ReactNode; label: string; value: string }) {
  return (
    <div className="flex items-center gap-1.5 rounded-md border border-border bg-deep-space-2/40 px-2.5 py-1">
      {icon}
      <span className="text-text-secondary">{label}</span>
      <span className="font-semibold text-text-primary">{value}</span>
    </div>
  );
}

function EmptyChartState() {
  return (
    <div className="flex h-full w-full flex-col items-center justify-center gap-2 rounded-lg border border-dashed border-border bg-deep-space-2/40 text-text-secondary">
      <LineChart className="h-8 w-8 opacity-50" />
      <p className="text-sm">从左侧自选股中选择一只股票</p>
    </div>
  );
}

export default MarketDataPage;
