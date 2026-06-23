/**
 * FactorSkeleton 测试
 *
 * 覆盖：
 *   - 骨架屏正确渲染
 *   - 列表和详情区域都有骨架
 *   - 响应式布局
 *   - 指标卡片数量正确
 *   - 图表骨架数量正确
 *   - 表格骨架正确
 *   - 自定义 listCount
 *   - 快照测试
 */

import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { FactorSkeleton } from '../FactorSkeleton';

describe('FactorSkeleton', () => {
  it('正确渲染骨架屏', () => {
    render(<FactorSkeleton />);
    const skeleton = screen.getByTestId('factor-skeleton');
    expect(skeleton).toBeInTheDocument();
    expect(skeleton).toHaveAttribute('aria-label', '因子数据加载中');
    expect(skeleton).toHaveAttribute('role', 'status');
  });

  it('包含左侧因子列表区域', () => {
    render(<FactorSkeleton />);
    const listArea = screen.getByTestId('factor-skeleton-list');
    expect(listArea).toBeInTheDocument();
  });

  it('包含右侧因子详情区域', () => {
    render(<FactorSkeleton />);
    const detailArea = screen.getByTestId('factor-skeleton-detail');
    expect(detailArea).toBeInTheDocument();
  });

  it('默认渲染 10 个因子行', () => {
    render(<FactorSkeleton />);
    const listArea = screen.getByTestId('factor-skeleton-list');
    const rows = listArea.querySelectorAll('.bg-deep-space-2\\/40');
    expect(rows.length).toBe(10);
  });

  it('支持自定义 listCount', () => {
    render(<FactorSkeleton listCount={5} />);
    const listArea = screen.getByTestId('factor-skeleton-list');
    const rows = listArea.querySelectorAll('.bg-deep-space-2\\/40');
    expect(rows.length).toBe(5);
  });

  it('详情区包含 3 个指标卡片', () => {
    render(<FactorSkeleton />);
    const metricsArea = screen.getByTestId('factor-skeleton-metrics');
    const cards = metricsArea.children;
    expect(cards.length).toBe(3);
  });

  it('详情区包含衰减分析图表骨架', () => {
    render(<FactorSkeleton />);
    const decayChart = screen.getByTestId('factor-skeleton-decay');
    expect(decayChart).toBeInTheDocument();
  });

  it('详情区包含分层回测图表骨架', () => {
    render(<FactorSkeleton />);
    const layeredChart = screen.getByTestId('factor-skeleton-layered');
    expect(layeredChart).toBeInTheDocument();
  });

  it('详情区包含相关性分析表格骨架', () => {
    render(<FactorSkeleton />);
    const table = screen.getByTestId('factor-skeleton-table');
    expect(table).toBeInTheDocument();
    // 表格应有 4 列表头 + 5 行数据
    const headers = table.querySelectorAll('.border-b .animate-pulse');
    expect(headers.length).toBe(4);
  });

  it('表格骨架包含 5 行数据', () => {
    render(<FactorSkeleton />);
    const table = screen.getByTestId('factor-skeleton-table');
    const rows = table.querySelectorAll('.flex.flex-col.gap-1 > div');
    expect(rows.length).toBe(5);
  });

  it('支持自定义 className', () => {
    render(<FactorSkeleton className="custom-skeleton-class" />);
    const skeleton = screen.getByTestId('factor-skeleton');
    expect(skeleton).toHaveClass('custom-skeleton-class');
  });

  it('图表骨架包含网格线和柱体', () => {
    render(<FactorSkeleton />);
    const decayChart = screen.getByTestId('factor-skeleton-decay');
    const bars = decayChart.querySelectorAll('.animate-pulse');
    expect(bars.length).toBeGreaterThan(10); // 标题 + 柱体（20个）
  });
});

describe('FactorSkeleton 响应式布局', () => {
  it('使用 flex 布局支持响应式', () => {
    render(<FactorSkeleton />);
    const skeleton = screen.getByTestId('factor-skeleton');
    expect(skeleton).toHaveClass('flex');
    expect(skeleton).toHaveClass('flex-col');
    expect(skeleton).toHaveClass('md:flex-row');
  });

  it('列表区域宽度为 1/3（桌面端）', () => {
    render(<FactorSkeleton />);
    const listArea = screen.getByTestId('factor-skeleton-list');
    expect(listArea).toHaveClass('md:w-1/3');
  });

  it('详情区域宽度为 2/3（桌面端）', () => {
    render(<FactorSkeleton />);
    const detailArea = screen.getByTestId('factor-skeleton-detail');
    expect(detailArea).toHaveClass('md:w-2/3');
  });
});

describe('FactorSkeleton 快照测试', () => {
  it('默认状态快照匹配', () => {
    const { container } = render(<FactorSkeleton />);
    expect(container.firstChild).toMatchSnapshot();
  });

  it('自定义 listCount 快照匹配', () => {
    const { container } = render(<FactorSkeleton listCount={5} />);
    expect(container.firstChild).toMatchSnapshot();
  });
});
