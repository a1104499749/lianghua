/**
 * CenterPanel — 中间面板（自然流布局）
 *
 * 布局原则（动态高度 + 整体可滚动）：
 *   - 不再使用垂直方向 react-resizable-panels（需要固定高度容器）
 *   - 三个区域自然垂直堆叠，内容决定高度
 *   - MarketInsight：自然高度，max-h 限制
 *   - KLineWorkspace：min-h 保证基本体验，副图叠加时高度动态增长
 *   - FeatureContent：完全由内容撑开，自然高度
 *
 * 布局结构：
 *   ┌─────────────────────────────────────┐
 *   │ MarketInsight (自然高度, max-h:180px) │
 *   ├─────────────────────────────────────┤
 *   │ KLineWorkspace (min-h:620px, 动态)   │
 *   │  ┌──────────┬──────────────────────┐│
 *   │  │ Strategy │ KLineChartArea       ││
 *   │  │ Monitor  │ (左右可拖拽分隔)      ││
 *   │  └──────────┴──────────────────────┘│
 *   ├─────────────────────────────────────┤
 *   │ FeatureContent (内容撑开, 无高度限制) │
 *   │  (因子面板/策略面板/回测面板等)      │
 *   └─────────────────────────────────────┘
 */

import { KLineChartArea } from '@domains/market-data/components/KLineChartArea';
import { StrategyMonitorPanel } from '@domains/strategy/components/StrategyMonitorPanel';
import { StrategyMarkerProvider } from '@domains/strategy/services/StrategyMarkerProvider';
import { KLineWorkspace, MarketInsight } from '@shared/components/kline';
import { getFeatureContentComponent } from '@shared/config/featureContentRegistry';
import { useGlobalStore } from '@shared/store/useGlobalStore';
import { useKLineLayoutStore } from '@shared/store/useKLineLayoutStore';
import { cn } from '@shared/utils/cn';
import type React from 'react';
import { Suspense, useCallback, useRef, useState } from 'react';

export interface CenterPanelProps {
  className?: string;
}

export const CenterPanel: React.FC<CenterPanelProps> = ({ className }) => {
  const currentDomain = useGlobalStore((s) => s.currentDomain);
  const currentSymbol = useGlobalStore((s) => s.currentSymbol);
  const FeatureContent = getFeatureContentComponent(currentDomain);
  const collapsed = useKLineLayoutStore((s) => s.collapsedByDomain[currentDomain]);
  const [klineAreaHeight, setKlineAreaHeight] = useState<number>(620);

  // 策略信号 overlay：由 FeatureContent 写入 Provider，KLineChartArea 读取并注册到 MarkerManager
  const strategyProviderRef = useRef<StrategyMarkerProvider>(new StrategyMarkerProvider());
  const [strategyMarkerVersion, setStrategyMarkerVersion] = useState(0);

  const handleStrategyOverlayChange = useCallback((name: string, signals: Record<string, number> | null) => {
    strategyProviderRef.current.setSignals(name, signals);
    setStrategyMarkerVersion((v) => v + 1);
  }, []);

  return (
    <main className={cn('flex min-w-0 flex-1 flex-col gap-2', className)}>
      {/* Section 1: MarketInsight — 自然高度，max-h 限制 */}
      <section className="shrink-0">
        <MarketInsight className="w-full" />
      </section>

      {/* Section 2: KLineWorkspace — 高度由 KLineChartArea 动态报告 */}
      <section className="shrink-0">
        {collapsed ? (
          <button
            type="button"
            onClick={() => useKLineLayoutStore.getState().toggleCollapsed(currentDomain)}
            className="flex h-16 w-full items-center justify-center rounded-md border border-border bg-deep-space-2/40 text-xs text-text-secondary transition-colors hover:border-quantum-blue/50 hover:text-quantum-blue-light focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-quantum-blue"
          >
            K 线已折叠（点击展开）
          </button>
        ) : (
          <KLineWorkspace
            height={klineAreaHeight}
            leftPanel={<StrategyMonitorPanel symbol={currentSymbol} />}
            rightPanel={
              <KLineChartArea
                symbol={currentSymbol}
                strategyMarkerProvider={strategyProviderRef.current}
                strategyMarkerVersion={strategyMarkerVersion}
                onHeightChange={setKlineAreaHeight}
              />
            }
            className="w-full"
          />
        )}
      </section>

      {/* Section 3: FeatureContent — 完全由内容撑开，无高度限制 */}
      <section className="w-full">
        <div className="flex w-full flex-col rounded-md border border-border bg-deep-space-2/40">
          <div className="flex shrink-0 items-center justify-between border-b border-border px-3 py-1.5">
            <span className="font-display text-xs font-semibold">FeatureContent</span>
            <span className="rounded bg-quantum-blue/15 px-1.5 py-0.5 font-mono text-[9px] text-quantum-blue-light">
              {currentDomain}
            </span>
          </div>
          <div className="w-full p-3">
            <Suspense
              fallback={
                <div className="flex h-32 items-center justify-center text-xs text-text-secondary">加载中...</div>
              }
            >
              <FeatureContent
                domain={currentDomain}
                symbol={currentSymbol}
                onOverlayChange={handleStrategyOverlayChange}
              />
            </Suspense>
          </div>
        </div>
      </section>
    </main>
  );
};

export default CenterPanel;
