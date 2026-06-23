/**
 * DataQualityBadge 测试
 *
 * 覆盖：
 *   - 不同分数的颜色正确
 *   - 不同尺寸正确
 *   - showLabel 控制
 *   - 边界值（0, 60, 70, 90, 100）
 *   - 分数夹取（超出范围）
 *   - 无障碍属性
 */

import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { DataQualityBadge, getQualityLevel, getQualityLabel } from '../DataQualityBadge';

describe('DataQualityBadge', () => {
  // ── 颜色分级测试 ──

  it('90+ 分数显示绿色（优秀）', () => {
    render(<DataQualityBadge score={95} />);
    const badge = screen.getByTestId('data-quality-badge');
    expect(badge).toHaveAttribute('data-quality-level', 'excellent');
    expect(badge).toHaveClass('text-quantum-growth');
  });

  it('70-89 分数显示黄色（良好）', () => {
    render(<DataQualityBadge score={80} />);
    const badge = screen.getByTestId('data-quality-badge');
    expect(badge).toHaveAttribute('data-quality-level', 'good');
    expect(badge).toHaveClass('text-yellow-500');
  });

  it('60-69 分数显示橙色（一般）', () => {
    render(<DataQualityBadge score={65} />);
    const badge = screen.getByTestId('data-quality-badge');
    expect(badge).toHaveAttribute('data-quality-level', 'fair');
    expect(badge).toHaveClass('text-orange-500');
  });

  it('<60 分数显示红色（不合格）', () => {
    render(<DataQualityBadge score={50} />);
    const badge = screen.getByTestId('data-quality-badge');
    expect(badge).toHaveAttribute('data-quality-level', 'poor');
    expect(badge).toHaveClass('text-quantum-loss');
  });

  // ── 边界值测试 ──

  it('边界值 90 属于优秀', () => {
    render(<DataQualityBadge score={90} />);
    expect(screen.getByTestId('data-quality-badge')).toHaveAttribute(
      'data-quality-level',
      'excellent',
    );
  });

  it('边界值 70 属于良好', () => {
    render(<DataQualityBadge score={70} />);
    expect(screen.getByTestId('data-quality-badge')).toHaveAttribute(
      'data-quality-level',
      'good',
    );
  });

  it('边界值 60 属于一般', () => {
    render(<DataQualityBadge score={60} />);
    expect(screen.getByTestId('data-quality-badge')).toHaveAttribute(
      'data-quality-level',
      'fair',
    );
  });

  it('边界值 0 属于不合格', () => {
    render(<DataQualityBadge score={0} />);
    expect(screen.getByTestId('data-quality-badge')).toHaveAttribute(
      'data-quality-level',
      'poor',
    );
  });

  it('边界值 100 属于优秀', () => {
    render(<DataQualityBadge score={100} />);
    expect(screen.getByTestId('data-quality-badge')).toHaveAttribute(
      'data-quality-level',
      'excellent',
    );
  });

  it('边界值 89 属于良好', () => {
    render(<DataQualityBadge score={89} />);
    expect(screen.getByTestId('data-quality-badge')).toHaveAttribute(
      'data-quality-level',
      'good',
    );
  });

  it('边界值 69 属于一般', () => {
    render(<DataQualityBadge score={69} />);
    expect(screen.getByTestId('data-quality-badge')).toHaveAttribute(
      'data-quality-level',
      'fair',
    );
  });

  it('边界值 59 属于不合格', () => {
    render(<DataQualityBadge score={59} />);
    expect(screen.getByTestId('data-quality-badge')).toHaveAttribute(
      'data-quality-level',
      'poor',
    );
  });

  // ── 分数显示测试 ──

  it('正确显示分数值', () => {
    render(<DataQualityBadge score={75} />);
    expect(screen.getByTestId('quality-badge-score')).toHaveTextContent('75');
  });

  it('分数四舍五入到整数', () => {
    render(<DataQualityBadge score={75.6} />);
    expect(screen.getByTestId('quality-badge-score')).toHaveTextContent('76');
  });

  it('超出 100 的分数被夹取到 100', () => {
    render(<DataQualityBadge score={150} />);
    expect(screen.getByTestId('quality-badge-score')).toHaveTextContent('100');
    expect(screen.getByTestId('data-quality-badge')).toHaveAttribute('data-score', '100');
  });

  it('低于 0 的分数被夹取到 0', () => {
    render(<DataQualityBadge score={-10} />);
    expect(screen.getByTestId('quality-badge-score')).toHaveTextContent('0');
    expect(screen.getByTestId('data-quality-badge')).toHaveAttribute('data-score', '0');
  });

  // ── 尺寸测试 ──

  it('sm 尺寸正确（默认）', () => {
    render(<DataQualityBadge score={80} size="sm" />);
    const badge = screen.getByTestId('data-quality-badge');
    expect(badge).toHaveClass('h-5');
    expect(badge).toHaveClass('text-[9px]');
  });

  it('md 尺寸正确', () => {
    render(<DataQualityBadge score={80} size="md" />);
    const badge = screen.getByTestId('data-quality-badge');
    expect(badge).toHaveClass('h-6');
    expect(badge).toHaveClass('text-[10px]');
  });

  it('lg 尺寸正确', () => {
    render(<DataQualityBadge score={80} size="lg" />);
    const badge = screen.getByTestId('data-quality-badge');
    expect(badge).toHaveClass('h-7');
    expect(badge).toHaveClass('text-xs');
  });

  it('默认尺寸为 sm', () => {
    render(<DataQualityBadge score={80} />);
    const badge = screen.getByTestId('data-quality-badge');
    expect(badge).toHaveClass('h-5');
  });

  // ── showLabel 测试 ──

  it('showLabel=false 时不显示标签（默认）', () => {
    render(<DataQualityBadge score={95} />);
    expect(screen.queryByTestId('quality-badge-label')).not.toBeInTheDocument();
  });

  it('showLabel=true 时显示标签', () => {
    render(<DataQualityBadge score={95} showLabel />);
    const label = screen.getByTestId('quality-badge-label');
    expect(label).toBeInTheDocument();
    expect(label).toHaveTextContent('优秀');
  });

  it('showLabel 时良好显示"良好"', () => {
    render(<DataQualityBadge score={80} showLabel />);
    expect(screen.getByTestId('quality-badge-label')).toHaveTextContent('良好');
  });

  it('showLabel 时一般显示"一般"', () => {
    render(<DataQualityBadge score={65} showLabel />);
    expect(screen.getByTestId('quality-badge-label')).toHaveTextContent('一般');
  });

  it('showLabel 时不合格显示"不合格"', () => {
    render(<DataQualityBadge score={50} showLabel />);
    expect(screen.getByTestId('quality-badge-label')).toHaveTextContent('不合格');
  });

  // ── 无障碍测试 ──

  it('具有正确的 aria-label', () => {
    render(<DataQualityBadge score={95} showLabel />);
    const badge = screen.getByTestId('data-quality-badge');
    expect(badge).toHaveAttribute('aria-label', '数据质量：95分，优秀');
    expect(badge).toHaveAttribute('role', 'status');
  });

  // ── 自定义 className 测试 ──

  it('支持自定义 className', () => {
    render(<DataQualityBadge score={80} className="my-custom-badge" />);
    expect(screen.getByTestId('data-quality-badge')).toHaveClass('my-custom-badge');
  });
});

describe('getQualityLevel', () => {
  it('90+ 返回 excellent', () => {
    expect(getQualityLevel(95)).toBe('excellent');
    expect(getQualityLevel(90)).toBe('excellent');
    expect(getQualityLevel(100)).toBe('excellent');
  });

  it('70-89 返回 good', () => {
    expect(getQualityLevel(80)).toBe('good');
    expect(getQualityLevel(70)).toBe('good');
    expect(getQualityLevel(89)).toBe('good');
  });

  it('60-69 返回 fair', () => {
    expect(getQualityLevel(65)).toBe('fair');
    expect(getQualityLevel(60)).toBe('fair');
    expect(getQualityLevel(69)).toBe('fair');
  });

  it('<60 返回 poor', () => {
    expect(getQualityLevel(50)).toBe('poor');
    expect(getQualityLevel(0)).toBe('poor');
    expect(getQualityLevel(59)).toBe('poor');
  });
});

describe('getQualityLabel', () => {
  it('返回正确的中文标签', () => {
    expect(getQualityLabel('excellent')).toBe('优秀');
    expect(getQualityLabel('good')).toBe('良好');
    expect(getQualityLabel('fair')).toBe('一般');
    expect(getQualityLabel('poor')).toBe('不合格');
  });
});
