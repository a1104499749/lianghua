/**
 * CenterPanel — V5 中间面板（第4列 flex-1）
 *
 * 1:1 复刻自 V5 HTML 的 .kline-main + .kl-body
 *
 * V5 布局结构（水平 flex）：
 *   ┌──────────────┬──────────────────────────────────────┐
 *   │ OrderBook    │ KLineChartArea (flex-1)              │
 *   │ Panel        │  ┌────────────────────────────────┐  │
 *   │ 200px        │  │ kl-toolbar                     │  │
 *   │              │  ├────────────────────────────────┤  │
 *   │ Tab栏        │  │ kl-price-bar (OHLCV)           │  │
 *   │ 卖5~卖1      │  ├────────────────────────────────┤  │
 *   │ ──价差──     │  │ chart-canvas (K线蜡烛图+副图)    │  │
 *   │ 买1~买5      │  ├────────────────────────────────┤  │
 *   │ 分时成交     │  │ marker-legend                  │  │
 *   └──────────────┴──────────────────────────────────────┘
 */

import { OrderBookPanel } from '@domains/market-data/components/OrderBookPanel';
import { KLineChartArea } from '@domains/market-data/components/KLineChartArea';
import { StrategyMarkerProvider } from '@domains/strategy/services/StrategyMarkerProvider';
import { useGlobalStore } from '@shared/store/useGlobalStore';
import { cn } from '@shared/utils/cn';
import type React from 'react';
import { useRef, useState } from 'react';

export interface CenterPanelProps {
  className?: string;
}

export const CenterPanel: React.FC<CenterPanelProps> = ({ className }) => {
  const currentSymbol = useGlobalStore((s) => s.currentSymbol);

  // 策略信号 overlay：由策略领域写入 Provider（如果启用）
  const strategyProviderRef = useRef<StrategyMarkerProvider>(new StrategyMarkerProvider());
  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  const [strategyMarkerVersion] = useState(0);

  return (
    <main
      className={cn(
        'flex h-full min-w-0 flex-col overflow-hidden bg-background',
        className,
      )}
    >
      {/* V5 kl-body: 水平布局 [ 盘口面板(200px) | K线图(flex-1) ] */}
      <div className="flex min-h-0 flex-1 flex-row overflow-hidden">
        {/* 左侧盘口面板（固定200px，可折叠） */}
        <OrderBookPanel symbol={currentSymbol} />

        {/* 右侧 K线图表区（flex-1 占满剩余空间） */}
        <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
          <KLineChartArea
            symbol={currentSymbol}
            strategyMarkerProvider={strategyProviderRef.current}
            strategyMarkerVersion={strategyMarkerVersion}
            className="h-full rounded-none border-0 border-l"
          />
        </div>
      </div>
    </main>
  );
};

export default CenterPanel;
