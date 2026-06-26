/**
 * backtest 领域组件测试
 *
 * 覆盖：
 *   - FeatureContent 回测配置表单 / 执行回测 / 结果展示
 *   - SmartContextPanel 最近回测结果展示
 */
import type { FeatureContentProps } from '@shared/config/featureContentRegistry';
import { fireEvent, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { renderWithProviders } from '@/test/testUtils';
import { FeatureContent } from '../components/FeatureContent';
import { SmartContextPanel } from '../components/SmartContextPanel';
import type { RunBacktestResponse } from '../types';

// ---- mock hooks ----
const mockUseRunBacktest = vi.fn();
vi.mock('../hooks', () => ({
  useRunBacktest: (...args: unknown[]) => mockUseRunBacktest(...args),
  useMultiStrategyBacktest: vi.fn(),
}));

// ---- mock store (selector 调用) ----
const backtestStoreState: { klineType: string; lastResult: RunBacktestResponse | null } = {
  klineType: 'K_DAY',
  lastResult: null,
};
vi.mock('../store/useBacktestStore', () => ({
  useBacktestStore: (selector: (s: typeof backtestStoreState) => unknown) => selector(backtestStoreState),
}));

// ---- fixtures ----
const idleMutation = {
  mutate: vi.fn(),
  isPending: false,
  isError: false,
  isSuccess: false,
  isIdle: true,
  data: undefined,
  error: null,
};

const resultData: RunBacktestResponse = {
  strategy: 'ma_cross',
  code: 'SH.600000',
  kline_type: 'K_DAY',
  execution_mode: 'T+1',
  total_return: 0.1234,
  sharpe: 1.5,
  max_drawdown: -0.08,
  win_rate: 0.6,
  total_trades: 12,
  metrics: {},
  pnl_report: { monthly_returns: [0.03, -0.02, 0.05] },
};

const defaultProps: FeatureContentProps = { domain: 'backtest', symbol: 'SH.600000' };

beforeEach(() => {
  vi.clearAllMocks();
  backtestStoreState.klineType = 'K_DAY';
  backtestStoreState.lastResult = null;
  mockUseRunBacktest.mockReturnValue({ ...idleMutation });
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe('backtest / FeatureContent', () => {
  it('渲染标题与当前股票/周期', () => {
    renderWithProviders(<FeatureContent {...defaultProps} />);
    expect(screen.getByText('回测与优化')).toBeInTheDocument();
    expect(screen.getByText(/当前股票：SH\.600000 · 周期 K_DAY/)).toBeInTheDocument();
  });

  it('策略输入框可编辑', () => {
    renderWithProviders(<FeatureContent {...defaultProps} />);
    const input = screen.getByDisplayValue('ma_cross') as HTMLInputElement;
    fireEvent.change(input, { target: { value: 'rsi_strategy' } });
    expect(input.value).toBe('rsi_strategy');
  });

  it('无 symbol 时执行回测按钮被禁用', () => {
    renderWithProviders(<FeatureContent {...defaultProps} symbol="" />);
    expect(screen.getByRole('button', { name: /执行回测/ })).toBeDisabled();
  });

  it('点击执行回测触发 mutate', () => {
    const mutate = vi.fn();
    mockUseRunBacktest.mockReturnValue({ ...idleMutation, mutate });
    renderWithProviders(<FeatureContent {...defaultProps} />);
    fireEvent.click(screen.getByRole('button', { name: /执行回测/ }));
    expect(mutate).toHaveBeenCalledTimes(1);
    expect(mutate).toHaveBeenCalledWith(
      expect.objectContaining({ code: 'SH.600000', strategy: 'ma_cross', initial_capital: 1_000_000 }),
    );
  });

  it('回测结果返回后渲染指标卡片', () => {
    mockUseRunBacktest.mockReturnValue({ ...idleMutation, data: resultData, isSuccess: true });
    renderWithProviders(<FeatureContent {...defaultProps} />);
    expect(screen.getByText('回测结果')).toBeInTheDocument();
    expect(screen.getByText('夏普')).toBeInTheDocument();
    expect(screen.getByText('1.50')).toBeInTheDocument();
  });

  it('回测失败显示错误提示', () => {
    mockUseRunBacktest.mockReturnValue({
      ...idleMutation,
      isError: true,
      error: new Error('boom'),
    });
    renderWithProviders(<FeatureContent {...defaultProps} />);
    expect(screen.getByText(/回测失败：boom/)).toBeInTheDocument();
  });
});

describe('backtest / SmartContextPanel', () => {
  it('无 lastResult 时显示暂无数据', () => {
    renderWithProviders(<SmartContextPanel domain="backtest" symbol="SH.600000" />);
    expect(screen.getAllByText('暂无数据').length).toBeGreaterThan(0);
  });

  it('lastResult 存在时渲染关键指标', () => {
    backtestStoreState.lastResult = resultData;
    renderWithProviders(<SmartContextPanel domain="backtest" symbol="SH.600000" />);
    expect(screen.getByText('关键指标')).toBeInTheDocument();
    expect(screen.getByText('ma_cross')).toBeInTheDocument();
    // 总收益 12.34%
    expect(screen.getByText('12.34%')).toBeInTheDocument();
    // 月度收益渲染（3 条）
    expect(screen.getByText('+3')).toBeInTheDocument();
  });

  it('点击叠加K线按钮触发 onAction', () => {
    const onAction = vi.fn();
    backtestStoreState.lastResult = resultData;
    renderWithProviders(<SmartContextPanel domain="backtest" symbol="SH.600000" onAction={onAction} />);
    fireEvent.click(screen.getByRole('button', { name: '+ 叠K线' }));
    expect(onAction).toHaveBeenCalledWith('add-to-kline-overlay', expect.objectContaining({ symbol: 'SH.600000' }));
  });
});
