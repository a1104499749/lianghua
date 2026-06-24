/**
 * KLineWorkspace — K 线工作区（左右分栏容器）
 *
 * 依据 docs/ui/10_渲染架构设计_SmartWorkspace_v3.md §9.2
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §5.2
 *
 * 左右分栏：
 *   - LEFT: StrategyMonitorPanel（胜率矩阵+预警+信号，DOM 渲染）
 *   - RIGHT: KLineChartArea（K 线蜡烛图，Canvas 渲染）
 *
 * 自适应尺寸：
 *   - LEFT: w:auto, min:28%, max:55%
 *   - RIGHT: flex:1, min:45%
 *
 * 高度原则：只定义业务 UI 大小，不限定外围容器大小。
 * 左右两栏顶部对齐，高度由各自内容决定，不强行等高。
 *
 * 使用 react-resizable-panels 实现可拖拽分隔（仅宽度方向）。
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
  /** 自定义类名 */
  className?: string;
}

export const KLineWorkspace: React.FC<KLineWorkspaceProps> = ({ leftPanel, rightPanel, className }) => {
  const klineLeftRightRatio = useGlobalStore((s) => s.klineLeftRightRatio);
  const setKlineLeftRightRatio = useGlobalStore((s) => s.setKlineLeftRightRatio);

  return (
    <div className={cn('flex w-full items-start', className)}>
      <Group
        orientation="horizontal"
        onLayoutChanged={(layout) => {
          // layout 是 { [panelId]: flexGrow } 映射，取第一个 panel 的值
          const firstValue = Object.values(layout)[0];
          if (typeof firstValue === 'number' && firstValue > 0) {
            // flexGrow 是相对值，需要归一化为百分比
            const total = Object.values(layout).reduce((sum: number, v) => sum + (typeof v === 'number' ? v : 0), 0);
            if (total > 0) {
              setKlineLeftRightRatio(firstValue / total);
            }
          }
        }}
        className="w-full"
      >
        {/* LEFT: Strategy Monitor Panel (自适应, min:28%, max:55%) */}
        <Panel
          defaultSize={`${klineLeftRightRatio * 100}%`}
          minSize="28%"
          maxSize="55%"
          className="strategy-monitor-panel"
        >
          {leftPanel}
        </Panel>

        <Separator className="w-1.5 bg-border transition-colors hover:bg-quantum-blue/50 cursor-col-resize" />

        {/* RIGHT: K-Line Chart Area (flex:1, min:45%) */}
        <Panel minSize="45%" className="kline-chart-area">
          {rightPanel}
        </Panel>
      </Group>
    </div>
  );
};

export default KLineWorkspace;
