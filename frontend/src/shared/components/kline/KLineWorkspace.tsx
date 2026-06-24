/**
 * KLineWorkspace — K 线工作区（左右分栏容器）
 *
 * 左右分栏（水平方向可拖拽分隔）：
 *   - LEFT: StrategyMonitorPanel（胜率矩阵+预警+信号，DOM 渲染）
 *   - RIGHT: KLineChartArea（K 线蜡烛图，Canvas 渲染）
 *
 * 高度策略（动态高度模式）：
 *   - height prop 由父组件传入（KLineChartArea 计算）
 *   - 水平方向使用 react-resizable-panels 做宽度拖拽
 */

import { useGlobalStore } from '@shared/store/useGlobalStore';
import { cn } from '@shared/utils/cn';
import type React from 'react';
import { Group, Panel, Separator } from 'react-resizable-panels';

export interface KLineWorkspaceProps {
  /** 左侧策略监控面板 */
  leftPanel: React.ReactNode;
  /** 右侧 K 线图表区 */
  rightPanel: React.ReactNode;
  /** 容器高度（像素），由右侧内容计算传入 */
  height?: number;
  /** 自定义类名 */
  className?: string;
}

const MIN_WORKSPACE_HEIGHT = 620;

export const KLineWorkspace: React.FC<KLineWorkspaceProps> = ({ leftPanel, rightPanel, height, className }) => {
  const klineLeftRightRatio = useGlobalStore((s) => s.klineLeftRightRatio);
  const setKlineLeftRightRatio = useGlobalStore((s) => s.setKlineLeftRightRatio);

  const resolvedHeight = Math.max(height ?? MIN_WORKSPACE_HEIGHT, MIN_WORKSPACE_HEIGHT);

  return (
    <div
      className={cn('relative w-full', className)}
      style={{ height: resolvedHeight }}
    >
      <Group
        orientation="horizontal"
        onLayoutChanged={(layout) => {
          const firstValue = Object.values(layout)[0];
          if (typeof firstValue === 'number' && firstValue > 0) {
            const total = Object.values(layout).reduce((sum: number, v) => sum + (typeof v === 'number' ? v : 0), 0);
            if (total > 0) {
              setKlineLeftRightRatio(firstValue / total);
            }
          }
        }}
        className="h-full w-full"
        style={{ height: resolvedHeight }}
      >
        {/* LEFT: Strategy Monitor Panel */}
        <Panel
          defaultSize={`${klineLeftRightRatio * 100}%`}
          minSize="28%"
          maxSize="55%"
          className="strategy-monitor-panel"
        >
          <div className="h-full w-full overflow-hidden pr-1.5">
            {leftPanel}
          </div>
        </Panel>

        <Separator className="w-1.5 bg-border transition-colors hover:bg-quantum-blue/50 cursor-col-resize" />

        {/* RIGHT: K-Line Chart Area */}
        <Panel minSize="45%" className="kline-chart-area">
          <div className="h-full w-full overflow-hidden">
            {rightPanel}
          </div>
        </Panel>
      </Group>
    </div>
  );
};

export default KLineWorkspace;
