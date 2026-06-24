/**
 * CenterPanel — 中间面板（三段式自然堆叠）
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §5
 * 依据 docs/ui/UI 布局重构0624.md
 *
 * 三段式布局（自然垂直堆叠，页面可滚动）：
 *   - Section 1: MarketInsight（市场消息面，自然高度，展开/收起）
 *   - Section 2: KLineWorkspace（K 线工作区，高度由业务UI内容决定）
 *   - Section 3: FeatureContent（动态功能区，完全由内容撑开）
 *
 * 高度原则：只定义具体业务功能的 UI 大小，不要限定外围的 UI 大小。
 * 外围容器由内容撑开，不做强行等高。
 *
 * V3.1 重构：移除垂直 react-resizable-panels，改为自然堆叠，
 * 支持页面整体垂直滚动，侧栏 sticky 跟随。
 */

import { KLineChartArea } from '@domains/market-data/components/KLineChartArea';
import { StrategyMonitorPanel } from '@domains/strategy/components/StrategyMonitorPanel';
import { StrategyMarkerProvider } from '@domains/strategy/services/StrategyMarkerProvider';
import { KLineWorkspace, MarketInsight } from '@shared/components/kline';
import { Skeleton } from '@shared/components/ui/Skeleton';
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

  // 策略信号 overlay：由 FeatureContent 写入 Provider，KLineChartArea 读取并注册到 MarkerManager
  const strategyProviderRef = useRef<StrategyMarkerProvider>(new StrategyMarkerProvider());
  const [strategyMarkerVersion, setStrategyMarkerVersion] = useState(0);

  const handleStrategyOverlayChange = useCallback((name: string, signals: Record<string, number> | null) => {
    strategyProviderRef.current.setSignals(name, signals);
    setStrategyMarkerVersion((v) => v + 1);
  }, []);

  return (
    <main className={cn('flex w-full min-w-0 flex-1 flex-col gap-2 p-2', className)}>
      {/* Section 1: MarketInsight (自然高度，展开/收起) */}
      <MarketInsight className="w-full" />

      {/* Section 2: KLineWorkspace (高度由业务UI内容决定，外围不限定大小) */}
      {collapsed ? (
        <button
          type="button"
          onClick={() => useKLineLayoutStore.getState().toggleCollapsed(currentDomain)}
          className="flex h-10 w-full items-center justify-center rounded-md border border-border bg-deep-space-2/40 text-xs text-text-secondary transition-colors hover:border-quantum-blue/50 hover:text-quantum-blue-light focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-quantum-blue"
        >
          K 线已折叠（点击展开）
        </button>
      ) : (
        <KLineWorkspace
          leftPanel={<StrategyMonitorPanel symbol={currentSymbol} />}
          rightPanel={
            <KLineChartArea
              symbol={currentSymbol}
              strategyMarkerProvider={strategyProviderRef.current}
              strategyMarkerVersion={strategyMarkerVersion}
            />
          }
          className="w-full"
        />
      )}

      {/* Section 3: FeatureContent (完全由内容撑开，无高度限制) */}
      <section className="flex w-full flex-col rounded-md border border-border bg-deep-space-2/40">
        <div className="flex shrink-0 items-center justify-between border-b border-border px-3 py-1.5">
          <span className="font-display text-xs font-semibold">FeatureContent</span>
          <span className="rounded bg-quantum-blue/15 px-1.5 py-0.5 font-mono text-[9px] text-quantum-blue-light">
            {currentDomain}
          </span>
        </div>
        <div className="w-full">
          <Suspense
            fallback={
              <div className="flex flex-col gap-2 p-3">
                <Skeleton className="h-6 w-32 rounded" />
                <div className="grid grid-cols-2 gap-2">
                  <Skeleton className="h-20 rounded" />
                  <Skeleton className="h-20 rounded" />
                </div>
                <Skeleton className="h-32 rounded" />
                <Skeleton className="h-24 rounded" />
              </div>
            }
          >
            <FeatureContent
              domain={currentDomain}
              symbol={currentSymbol}
              onOverlayChange={handleStrategyOverlayChange}
            />
          </Suspense>
        </div>
      </section>
    </main>
  );
};

export default CenterPanel;
