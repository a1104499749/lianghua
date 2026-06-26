/**
 * risk 领域组件测试
 *
 * 覆盖：
 *   - FeatureContent 风控配置 / 开仓检查 / 风险指标
 *   - SmartContextPanel 风控配置概览 / 风险预警
 */
import type { FeatureContentProps } from '@shared/config/featureContentRegistry';
import { fireEvent, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { renderWithProviders } from '@/test/testUtils';
import { FeatureContent } from '../components/FeatureContent';
import { SmartContextPanel } from '../components/SmartContextPanel';
import type { RiskMetricsResult, RiskProfile } from '../types';

// ---- mock hooks ----
const mockUseRiskProfile = vi.fn();
const mockUseCheckEntry = vi.fn();
const mockUseEvaluateRiskMetrics = vi.fn();
vi.mock('../hooks', () => ({
  useRiskProfile: (...args: unknown[]) => mockUseRiskProfile(...args),
  useCheckEntry: (...args: unknown[]) => mockUseCheckEntry(...args),
  useEvaluateRiskMetrics: (...args: unknown[]) => mockUseEvaluateRiskMetrics(...args),
  useCheckExit: vi.fn(),
  useCheckConcentration: vi.fn(),
  useCheckDrawdown: vi.fn(),
  useUpdateRiskProfile: vi.fn(),
}));

// ---- fixtures ----
const profileData: RiskProfile = {
  stop_loss: { pct: 0.05 },
  take_profit: { pct: 0.15 },
  drawdown: { max_drawdown_pct: 0.1 },
  concentration: { max_single_position: 0.3, max_sector_exposure: 0.5 },
};

const metricsData: RiskMetricsResult = {
  sharpe: 1.8,
  max_drawdown: -0.12,
  volatility: 0.2,
  var_95: -0.025,
  cvar_95: -0.04,
  calmar: 1.5,
};

const idleMutation = {
  mutate: vi.fn(),
  isPending: false,
  isError: false,
  isSuccess: false,
  isIdle: true,
  data: undefined,
  error: null,
};

const defaultProps: FeatureContentProps = { domain: 'risk', symbol: 'SH.600000' };

beforeEach(() => {
  vi.clearAllMocks();
  mockUseRiskProfile.mockReturnValue({ data: profileData, isLoading: false, error: null });
  mockUseCheckEntry.mockReturnValue({ ...idleMutation });
  mockUseEvaluateRiskMetrics.mockReturnValue({ ...idleMutation });
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe('risk / FeatureContent', () => {
  it('渲染标题与风控配置项', () => {
    renderWithProviders(<FeatureContent {...defaultProps} />);
    expect(screen.getByText('风险监控')).toBeInTheDocument();
    expect(screen.getByText('风控配置')).toBeInTheDocument();
    expect(screen.getByText('止损')).toBeInTheDocument();
    expect(screen.getByText('止盈')).toBeInTheDocument();
    expect(screen.getByText('5.0%')).toBeInTheDocument(); // 止损 5%
    expect(screen.getByText('15.0%')).toBeInTheDocument(); // 止盈 15%
  });

  it('价格/股数输入可编辑', () => {
    renderWithProviders(<FeatureContent {...defaultProps} />);
    const inputs = screen.getAllByRole('spinbutton');
    // 价格 input（step=0.01）
    const priceInput = inputs.find((i) => (i as HTMLInputElement).step === '0.01') as HTMLInputElement;
    fireEvent.change(priceInput, { target: { value: '12.5' } });
    expect(priceInput.value).toBe('12.5');
  });

  it('价格或股数为 0 时检查开仓按钮被禁用', () => {
    renderWithProviders(<FeatureContent {...defaultProps} />);
    expect(screen.getByRole('button', { name: /检查开仓/ })).toBeDisabled();
  });

  it('填入价格股数后点击检查开仓触发 mutate', () => {
    const mutate = vi.fn();
    mockUseCheckEntry.mockReturnValue({ ...idleMutation, mutate });
    renderWithProviders(<FeatureContent {...defaultProps} />);
    const inputs = screen.getAllByRole('spinbutton');
    const priceInput = inputs.find((i) => (i as HTMLInputElement).step === '0.01') as HTMLInputElement;
    const sharesInput = inputs.find((i) => (i as HTMLInputElement).step === '100') as HTMLInputElement;
    fireEvent.change(priceInput, { target: { value: '10' } });
    fireEvent.change(sharesInput, { target: { value: '200' } });
    fireEvent.click(screen.getByRole('button', { name: /检查开仓/ }));
    expect(mutate).toHaveBeenCalledWith({ code: 'SH.600000', price: 10, shares: 200 });
  });

  it('风险指标评估后渲染指标卡片', () => {
    mockUseEvaluateRiskMetrics.mockReturnValue({ ...idleMutation, data: metricsData, isSuccess: true });
    renderWithProviders(<FeatureContent {...defaultProps} />);
    expect(screen.getByText('风险指标')).toBeInTheDocument();
    expect(screen.getByText('1.80')).toBeInTheDocument(); // 夏普
    expect(screen.getByText('-12.0%')).toBeInTheDocument(); // 最大回撤
  });

  it('风控配置加载失败显示错误提示', () => {
    mockUseRiskProfile.mockReturnValue({ data: undefined, isLoading: false, error: new Error('profile boom') });
    renderWithProviders(<FeatureContent {...defaultProps} />);
    expect(screen.getByText(/加载失败：profile boom/)).toBeInTheDocument();
  });
});

describe('risk / SmartContextPanel', () => {
  it('渲染风控配置概览', () => {
    renderWithProviders(<SmartContextPanel domain="risk" symbol="SH.600000" />);
    expect(screen.getByText('风险仪表盘')).toBeInTheDocument();
    expect(screen.getByText('风控配置')).toBeInTheDocument();
    expect(screen.getByText('止损')).toBeInTheDocument();
    expect(screen.getByText('5.0%')).toBeInTheDocument();
  });

  it('风险预警评估后渲染指标', () => {
    mockUseEvaluateRiskMetrics.mockReturnValue({
      ...idleMutation,
      data: metricsData,
      isSuccess: true,
      isPending: false,
    });
    renderWithProviders(<SmartContextPanel domain="risk" symbol="SH.600000" />);
    expect(screen.getByText('风险预警')).toBeInTheDocument();
    expect(screen.getByText('夏普比率')).toBeInTheDocument();
    expect(screen.getByText('1.80')).toBeInTheDocument();
  });

  it('点击设置止损按钮触发 onAction', () => {
    const onAction = vi.fn();
    renderWithProviders(<SmartContextPanel domain="risk" symbol="SH.600000" onAction={onAction} />);
    fireEvent.click(screen.getByRole('button', { name: '设置止损' }));
    expect(onAction).toHaveBeenCalledWith('set-stop-loss', expect.objectContaining({ symbol: 'SH.600000' }));
  });

  it('风控配置加载失败显示错误提示', () => {
    mockUseRiskProfile.mockReturnValue({ data: undefined, isLoading: false, error: new Error('dash boom') });
    renderWithProviders(<SmartContextPanel domain="risk" symbol="SH.600000" />);
    expect(screen.getByText(/加载失败：dash boom/)).toBeInTheDocument();
  });
});
