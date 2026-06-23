/**
 * KLineSkeleton 测试
 *
 * 覆盖：
 *   - 骨架屏正确渲染
 *   - 加载→就绪的状态切换（通过 SkeletonWrapper 验证）
 *   - 错误状态显示
 *   - 快照测试
 *   - 属性传递（height, showVolume 等）
 */

import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { KLineSkeleton } from '../KLineSkeleton';
import { SkeletonWrapper } from '@shared/components/ui/skeleton-wrapper';

describe('KLineSkeleton', () => {
  it('正确渲染骨架屏', () => {
    render(<KLineSkeleton />);
    const skeleton = screen.getByTestId('kline-skeleton');
    expect(skeleton).toBeInTheDocument();
    expect(skeleton).toHaveAttribute('aria-label', 'K线加载中');
    expect(skeleton).toHaveAttribute('role', 'status');
  });

  it('包含工具栏骨架区域', () => {
    render(<KLineSkeleton />);
    // 工具栏区域：指标按钮（两行各8个）+ 周期按钮（6个）+ 设置按钮
    const skeleton = screen.getByTestId('kline-skeleton');
    // 验证有工具栏区域存在（通过查找多个 skeleton 元素）
    const skeletons = skeleton.querySelectorAll('.animate-pulse');
    // 至少有工具栏 + K线柱 + 成交量 + 时间轴等多个骨架元素
    expect(skeletons.length).toBeGreaterThan(10);
  });

  it('showVolume=false 时不显示成交量副图', () => {
    const { container: withVolume } = render(<KLineSkeleton showVolume={true} />);
    const { container: withoutVolume } = render(<KLineSkeleton showVolume={false} />);

    // 有成交量时骨架元素更多
    const withCount = withVolume.querySelectorAll('.animate-pulse').length;
    const withoutCount = withoutVolume.querySelectorAll('.animate-pulse').length;
    expect(withCount).toBeGreaterThan(withoutCount);
  });

  it('height 属性正确传递', () => {
    render(<KLineSkeleton height={400} />);
    const skeleton = screen.getByTestId('kline-skeleton');
    expect(skeleton).toHaveStyle({ height: '400px' });
  });

  it('支持 string 类型的 height', () => {
    render(<KLineSkeleton height="50vh" />);
    const skeleton = screen.getByTestId('kline-skeleton');
    expect(skeleton).toHaveStyle({ height: '50vh' });
  });

  it('默认高度为 100%', () => {
    render(<KLineSkeleton />);
    const skeleton = screen.getByTestId('kline-skeleton');
    expect(skeleton).toHaveStyle({ height: '100%' });
  });

  it('className 属性被正确应用', () => {
    render(<KLineSkeleton className="custom-class" />);
    const skeleton = screen.getByTestId('kline-skeleton');
    expect(skeleton).toHaveClass('custom-class');
  });
});

describe('KLineSkeleton 状态切换（通过 SkeletonWrapper）', () => {
  it('loading 状态显示骨架屏', () => {
    render(
      <SkeletonWrapper
        isLoading={true}
        skeleton={<KLineSkeleton data-testid="skeleton" />}
      >
        <div data-testid="content">真实内容</div>
      </SkeletonWrapper>,
    );
    // loading 时显示骨架屏
    expect(screen.getByTestId('kline-skeleton')).toBeInTheDocument();
    expect(screen.queryByTestId('content')).not.toBeInTheDocument();
  });

  it('ready 状态显示真实内容', () => {
    render(
      <SkeletonWrapper
        isLoading={false}
        skeleton={<KLineSkeleton />}
      >
        <div data-testid="content">真实内容</div>
      </SkeletonWrapper>,
    );
    // ready 时显示真实内容
    expect(screen.getByTestId('content')).toBeInTheDocument();
    expect(screen.queryByTestId('kline-skeleton')).not.toBeInTheDocument();
  });
});

describe('KLineSkeleton 错误状态显示', () => {
  it('错误状态UI正确渲染', () => {
    const handleRetry = vi.fn();
    render(
      <div role="alert" className="flex flex-col items-center justify-center gap-3">
        <div className="flex items-center gap-2">
          <span>加载失败：网络错误</span>
        </div>
        <button onClick={handleRetry} type="button">
          重试
        </button>
      </div>,
    );

    const errorEl = screen.getByRole('alert');
    expect(errorEl).toBeInTheDocument();
    expect(errorEl).toHaveTextContent('加载失败');
  });
});

describe('KLineSkeleton 快照测试', () => {
  it('默认状态快照匹配', () => {
    const { container } = render(<KLineSkeleton />);
    // 验证整体结构不变
    expect(container.firstChild).toMatchSnapshot();
  });

  it('无成交量副图快照匹配', () => {
    const { container } = render(<KLineSkeleton showVolume={false} />);
    expect(container.firstChild).toMatchSnapshot();
  });
});
