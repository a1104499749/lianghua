/**
 * DataLineageModal 测试
 *
 * 覆盖：
 *   - 弹窗正确显示和关闭
 *   - 血缘链路正确渲染
 *   - 处理步骤列表正确
 *   - 质量评分显示正确
 *   - 按钮点击事件
 *   - 版本号和计算引擎显示
 *   - 复制血缘ID功能
 *   - 不同质量分数的颜色
 */

import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi, beforeEach } from 'vitest';
import { DataLineageModal, type DataLineageModalProps } from '../DataLineageModal';

// ── 测试数据 ──────────────────────────────────────────────

const defaultProps: DataLineageModalProps = {
  open: true,
  onOpenChange: vi.fn(),
  factorName: 'momentum_5',
  version: 'v3',
  computeTime: '2024-01-15T14:30:25Z',
  durationMs: 23,
  engine: 'TA-Lib',
  qualityScore: 98,
  lineageId: 'lin-abc123def456',
  lineageNodes: [
    {
      id: 'source',
      label: '富途 OpenD 数据源',
      type: 'source',
      description: '原始行情数据',
    },
    {
      id: 'kline',
      label: 'K线 v2 (SH.600519, 日线, 前复权)',
      type: 'intermediate',
      description: '1200 根 K 线',
    },
    {
      id: 'factor',
      label: '因子值 v3',
      type: 'result',
      description: 'momentum_5 因子计算结果',
    },
  ],
  steps: [
    { step: 1, name: '拉取 K 线数据', description: '1200 根' },
    { step: 2, name: '前复权计算', description: '基于分红配股数据' },
    { step: 3, name: 'TA-Lib ROC 计算', description: '动量因子核心算法' },
    { step: 4, name: '质量校验', description: '98 分' },
  ],
  onVersionCompare: vi.fn(),
  onRollback: vi.fn(),
};

// ── 测试套件 ──────────────────────────────────────────────

describe('DataLineageModal', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('open=true 时弹窗显示', () => {
    render(<DataLineageModal {...defaultProps} />);
    const modal = screen.getByTestId('data-lineage-modal');
    expect(modal).toBeInTheDocument();
  });

  it('open=false 时弹窗不显示', () => {
    render(<DataLineageModal {...defaultProps} open={false} />);
    expect(screen.queryByTestId('data-lineage-modal')).not.toBeInTheDocument();
  });

  it('弹窗标题为"数据溯源"', () => {
    render(<DataLineageModal {...defaultProps} />);
    expect(screen.getByText('数据溯源')).toBeInTheDocument();
  });

  it('正确显示因子名称', () => {
    render(<DataLineageModal {...defaultProps} />);
    expect(screen.getByTestId('lineage-factor-name')).toHaveTextContent('momentum_5');
  });

  it('正确显示版本号', () => {
    render(<DataLineageModal {...defaultProps} />);
    expect(screen.getByTestId('lineage-version')).toHaveTextContent('v3');
  });

  it('正确显示计算引擎', () => {
    render(<DataLineageModal {...defaultProps} />);
    expect(screen.getByTestId('lineage-engine')).toHaveTextContent('TA-Lib');
  });

  it('正确显示计算耗时', () => {
    render(<DataLineageModal {...defaultProps} />);
    expect(screen.getByText('23ms')).toBeInTheDocument();
  });

  it('显示基本信息区域', () => {
    render(<DataLineageModal {...defaultProps} />);
    expect(screen.getByTestId('lineage-basic-info')).toBeInTheDocument();
  });
});

describe('DataLineageModal 质量评分', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('正确显示质量评分数值', () => {
    render(<DataLineageModal {...defaultProps} />);
    expect(screen.getByTestId('quality-score-value')).toHaveTextContent('98');
  });

  it('90+ 分数显示绿色（优秀）', () => {
    render(<DataLineageModal {...defaultProps} qualityScore={95} />);
    const scoreValue = screen.getByTestId('quality-score-value');
    expect(scoreValue).toHaveClass('text-quantum-growth');
  });

  it('70-89 分数显示黄色（良好）', () => {
    render(<DataLineageModal {...defaultProps} qualityScore={80} />);
    const scoreValue = screen.getByTestId('quality-score-value');
    expect(scoreValue).toHaveClass('text-yellow-500');
  });

  it('60-69 分数显示橙色（一般）', () => {
    render(<DataLineageModal {...defaultProps} qualityScore={65} />);
    const scoreValue = screen.getByTestId('quality-score-value');
    expect(scoreValue).toHaveClass('text-orange-500');
  });

  it('<60 分数显示红色（不合格）', () => {
    render(<DataLineageModal {...defaultProps} qualityScore={50} />);
    const scoreValue = screen.getByTestId('quality-score-value');
    expect(scoreValue).toHaveClass('text-quantum-loss');
  });

  it('质量评分进度条宽度正确', () => {
    render(<DataLineageModal {...defaultProps} qualityScore={75} />);
    const bar = screen.getByTestId('quality-score-bar');
    expect(bar).toHaveStyle({ width: '75%' });
  });

  it('质量评分区域存在', () => {
    render(<DataLineageModal {...defaultProps} />);
    expect(screen.getByTestId('lineage-quality-score')).toBeInTheDocument();
  });

  it('质量图标正确渲染', () => {
    render(<DataLineageModal {...defaultProps} />);
    expect(screen.getByTestId('quality-icon')).toBeInTheDocument();
  });
});

describe('DataLineageModal 血缘链路', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('血缘链路区域存在', () => {
    render(<DataLineageModal {...defaultProps} />);
    expect(screen.getByTestId('lineage-chain')).toBeInTheDocument();
  });

  it('正确渲染所有血缘节点', () => {
    render(<DataLineageModal {...defaultProps} />);
    expect(screen.getByTestId('lineage-node-source')).toBeInTheDocument();
    expect(screen.getByTestId('lineage-node-kline')).toBeInTheDocument();
    expect(screen.getByTestId('lineage-node-factor')).toBeInTheDocument();
  });

  it('节点数量与 lineageNodes 数组一致', () => {
    render(<DataLineageModal {...defaultProps} />);
    const chain = screen.getByTestId('lineage-chain');
    const nodes = chain.querySelectorAll('[data-testid^="lineage-node-"]');
    expect(nodes.length).toBe(defaultProps.lineageNodes.length);
  });

  it('源节点显示数据源标签', () => {
    render(<DataLineageModal {...defaultProps} />);
    expect(screen.getByText('富途 OpenD 数据源')).toBeInTheDocument();
  });

  it('结果节点显示因子值标签', () => {
    render(<DataLineageModal {...defaultProps} />);
    expect(screen.getByText('因子值 v3')).toBeInTheDocument();
  });
});

describe('DataLineageModal 处理步骤', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('处理步骤区域存在', () => {
    render(<DataLineageModal {...defaultProps} />);
    expect(screen.getByTestId('lineage-steps')).toBeInTheDocument();
  });

  it('正确渲染所有处理步骤', () => {
    render(<DataLineageModal {...defaultProps} />);
    defaultProps.steps.forEach((step) => {
      expect(screen.getByTestId(`processing-step-${step.step}`)).toBeInTheDocument();
    });
  });

  it('步骤数量与 steps 数组一致', () => {
    render(<DataLineageModal {...defaultProps} />);
    const stepsContainer = screen.getByTestId('lineage-steps');
    const stepItems = stepsContainer.querySelectorAll('[data-testid^="processing-step-"]');
    expect(stepItems.length).toBe(defaultProps.steps.length);
  });

  it('每个步骤显示名称', () => {
    render(<DataLineageModal {...defaultProps} />);
    expect(screen.getByText('拉取 K 线数据')).toBeInTheDocument();
    expect(screen.getByText('前复权计算')).toBeInTheDocument();
    expect(screen.getByText('TA-Lib ROC 计算')).toBeInTheDocument();
    expect(screen.getByText('质量校验')).toBeInTheDocument();
  });
});

describe('DataLineageModal 按钮交互', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('版本对比按钮点击触发 onVersionCompare', () => {
    render(<DataLineageModal {...defaultProps} />);
    const btn = screen.getByTestId('btn-version-compare');
    fireEvent.click(btn);
    expect(defaultProps.onVersionCompare).toHaveBeenCalledTimes(1);
  });

  it('回滚按钮点击触发 onRollback', () => {
    render(<DataLineageModal {...defaultProps} />);
    const btn = screen.getByTestId('btn-rollback');
    fireEvent.click(btn);
    expect(defaultProps.onRollback).toHaveBeenCalledTimes(1);
  });

  it('复制血缘ID按钮存在', () => {
    render(<DataLineageModal {...defaultProps} />);
    expect(screen.getByTestId('btn-copy-lineage-id')).toBeInTheDocument();
  });

  it('复制按钮显示"复制血缘ID"文字', () => {
    render(<DataLineageModal {...defaultProps} />);
    expect(screen.getByTestId('btn-copy-lineage-id')).toHaveTextContent('复制血缘ID');
  });

  it('版本对比按钮显示正确文字', () => {
    render(<DataLineageModal {...defaultProps} />);
    expect(screen.getByTestId('btn-version-compare')).toHaveTextContent('版本对比');
  });

  it('回滚按钮显示正确文字', () => {
    render(<DataLineageModal {...defaultProps} />);
    expect(screen.getByTestId('btn-rollback')).toHaveTextContent('回滚');
  });
});

describe('DataLineageModal 边界情况', () => {
  it('单节点血缘链路正常渲染', () => {
    render(
      <DataLineageModal
        {...defaultProps}
        lineageNodes={[
          { id: 'single', label: '单一节点', type: 'result' },
        ]}
      />,
    );
    expect(screen.getByTestId('lineage-node-single')).toBeInTheDocument();
  });

  it('空步骤列表正常渲染', () => {
    render(<DataLineageModal {...defaultProps} steps={[]} />);
    expect(screen.getByTestId('lineage-steps')).toBeInTheDocument();
  });

  it('质量分数 0 正常显示', () => {
    render(<DataLineageModal {...defaultProps} qualityScore={0} />);
    expect(screen.getByTestId('quality-score-value')).toHaveTextContent('0');
  });

  it('质量分数 100 正常显示', () => {
    render(<DataLineageModal {...defaultProps} qualityScore={100} />);
    expect(screen.getByTestId('quality-score-value')).toHaveTextContent('100');
  });
});
