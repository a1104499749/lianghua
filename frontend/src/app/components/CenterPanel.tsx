/**
 * CenterPanel — 中间面板（三段式）
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §5
 * 依据 docs/ui/10_渲染架构设计_SmartWorkspace_v3.md §4.1
 *
 * 三段式布局（自适应高度）：
 *   - Section 1: MarketInsight（市场消息面，h:auto, max:200px）
 *   - Section 2: KLineWorkspace（K 线工作区，flex:1, min:300px）
 *   - Section 3: FeatureContent（动态功能区，h:auto, min:200px）
 *
 * 使用 react-resizable-panels 实现 Section 1/2/3 之间的可拖拽分隔。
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
import { Group, Panel, Separator } from 'react-resizable-panels';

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

  const handleStrategyOverlayChange = useCallback(
    (name: string, signals: Record<string, number> | null) => {
      strategyProviderRef.current.setSignals(name, signals);
      setStrategyMarkerVersion((v) => v + 1);
    },
    [],
  );

  return (
    <main className={cn('flex h-full w-full min-w-0 flex-1 flex-col gap-2 overflow-hidden p-2', className)}>
      <Group orientation="vertical" className="flex-1">
        {/* Section 1: MarketInsight (h:auto, max:200px) */}
        <Panel defaultSize="12%" minSize="5%" maxSize="25%">
          <MarketInsight className="h-full" />
        </Panel>

        <Separator className="h-1.5 bg-border transition-colors hover:bg-quantum-blue/50 cursor-row-resize" />

        {/* Section 2: KLineWorkspace (flex:1, min:300px) */}
        <Panel minSize="30%">
          {collapsed ? (
            <button
              type="button"
              onClick={() => useKLineLayoutStore.getState().toggleCollapsed(currentDomain)}
              className="flex h-full w-full items-center justify-center rounded-md border border-border bg-deep-space-2/40 text-xs text-text-secondary transition-colors hover:border-quantum-blue/50 hover:text-quantum-blue-light focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-quantum-blue"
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
              className="h-full"
            />
          )}
        </Panel>

        <Separator className="h-1.5 bg-border transition-colors hover:bg-quantum-blue/50 cursor-row-resize" />

        {/* Section 3: FeatureContent (h:auto, min:200px) */}
        <Panel defaultSize="25%" minSize="15%">
          <section className="flex h-full w-full flex-col overflow-hidden rounded-md border border-border bg-deep-space-2/40">
            <div className="flex shrink-0 items-center justify-between border-b border-border px-3 py-1.5">
              <span className="font-display text-xs font-semibold">FeatureContent</span>
              <span className="rounded bg-quantum-blue/15 px-1.5 py-0.5 font-mono text-[9px] text-quantum-blue-light">
                {currentDomain}
              </span>
            </div>
            <div className="min-h-0 flex-1 overflow-y-auto scrollbar-thin">
              <Suspense
                fallback={
                  <div className="flex h-full items-center justify-center text-xs text-text-secondary">加载中...</div>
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
        </Panel>
      </Group>
    </main>
  );
};

export default CenterPanel;
