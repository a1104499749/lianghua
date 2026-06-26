/**
 * factor 领域组件测试
 *
 * 覆盖：
 *   - FeatureContent 占位渲染
 *   - SmartContextPanel 标题/因子计数/分类列表/计算按钮/分类折叠
 *
 * 数据层 hooks 通过 vi.mock 替换，避免真实网络请求。
 */
import type { FeatureContentProps } from '@shared/config/featureContentRegistry';
import { fireEvent, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { renderWithProviders } from '@/test/testUtils';
import { FeatureContent } from '../components/FeatureContent';
import { SmartContextPanel } from '../components/SmartContextPanel';
import type { BestFactorsResponse, FactorFullEvaluationResponse, FactorListResponse } from '../types';

// ---- mock hooks barrel ----
const mockUseFactorList = vi.fn();
const mockUseFactorFullEvaluation = vi.fn();
const mockUseBestFactors = vi.fn();
const mockUseFactorCorrelation = vi.fn();

vi.mock('../hooks', () => ({
  useFactorList: (...args: unknown[]) => mockUseFactorList(...args),
  useFactorFullEvaluation: (...args: unknown[]) => mockUseFactorFullEvaluation(...args),
  useBestFactors: (...args: unknown[]) => mockUseBestFactors(...args),
  useFactorCorrelation: (...args: unknown[]) => mockUseFactorCorrelation(...args),
}));

// ---- mock store (selector 调用模式) ----
const factorStoreState = { klineType: 'K_DAY' };
vi.mock('../store', () => ({
  useFactorStore: (selector: (s: typeof factorStoreState) => unknown) => selector(factorStoreState),
}));

// ---- fixtures ----
const factorListData: FactorListResponse = {
  count: 2,
  factors: [
    { name: 'A_mom', category: '价格动量' },
    { name: 'B_pattern', category: 'K线形态' },
  ],
} as unknown as FactorListResponse;

const fullEvalData: FactorFullEvaluationResponse = {
  results: [
    { factor: 'A_mom', ic: 0.06, ir: 0.4 },
    { factor: 'B_pattern', ic: -0.02, ir: -0.1 },
  ],
} as unknown as FactorFullEvaluationResponse;

const bestData: BestFactorsResponse = {
  best: [{ factor: 'A_mom', ic: 0.06 }],
} as unknown as BestFactorsResponse;

const idleMutation = {
  mutate: vi.fn(),
  isPending: false,
  data: undefined,
  isSuccess: false,
  isError: false,
  isIdle: true,
};

const defaultProps: FeatureContentProps = { domain: 'factor', symbol: 'SH.600000' };

beforeEach(() => {
  vi.clearAllMocks();
  mockUseFactorList.mockReturnValue({ data: factorListData, isLoading: false, error: null });
  mockUseFactorFullEvaluation.mockReturnValue({ ...idleMutation });
  mockUseBestFactors.mockReturnValue({ ...idleMutation });
  mockUseFactorCorrelation.mockReturnValue({ data: undefined, isLoading: false });
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe('factor / FeatureContent', () => {
  it('渲染占位文本与 symbol', () => {
    renderWithProviders(<FeatureContent {...defaultProps} />);
    expect(screen.getByText(/个股关联资料（开发中）/)).toBeInTheDocument();
    expect(screen.getByText(/SH\.600000/)).toBeInTheDocument();
  });
});

describe('factor / SmartContextPanel', () => {
  it('渲染标题与因子计数徽标', () => {
    renderWithProviders(<SmartContextPanel domain="factor" symbol="SH.600000" />);
    expect(screen.getByText('因子研究')).toBeInTheDocument();
    // 计数徽标取自 factorList.count = 2
    expect(screen.getByText('2 因子')).toBeInTheDocument();
  });

  it('因子列表加载中显示加载提示', () => {
    mockUseFactorList.mockReturnValue({ data: undefined, isLoading: true, error: null });
    renderWithProviders(<SmartContextPanel domain="factor" symbol="SH.600000" />);
    expect(screen.getByText('加载因子库...')).toBeInTheDocument();
  });

  it('因子列表加载失败显示错误提示', () => {
    mockUseFactorList.mockReturnValue({
      data: undefined,
      isLoading: false,
      error: new Error('boom'),
    });
    renderWithProviders(<SmartContextPanel domain="factor" symbol="SH.600000" />);
    expect(screen.getByText('加载失败')).toBeInTheDocument();
  });

  it('渲染分类区块，点击分类头展开因子列表', () => {
    renderWithProviders(<SmartContextPanel domain="factor" symbol="SH.600000" />);
    // 分类区块头中 id 与 label 同名（category 字段），故匹配多个元素
    expect(screen.getAllByText('价格动量').length).toBeGreaterThan(0);
    expect(screen.getAllByText('K线形态').length).toBeGreaterThan(0);
    // 初始展开状态 {A:true} 不匹配中文分类 id → 因子名默认不可见
    expect(screen.queryByText('A_mom')).not.toBeInTheDocument();
    // 点击「价格动量」分类头按钮展开
    fireEvent.click(screen.getByRole('button', { name: /价格动量/ }));
    expect(screen.getByText('A_mom')).toBeInTheDocument();
  });

  it('点击计算按钮触发 fullEvaluation mutate', () => {
    const mutate = vi.fn();
    mockUseFactorFullEvaluation.mockReturnValue({ ...idleMutation, mutate });
    renderWithProviders(<SmartContextPanel domain="factor" symbol="SH.600000" />);
    const btn = screen.getByRole('button', { name: '计算IC/IR' });
    fireEvent.click(btn);
    expect(mutate).toHaveBeenCalledTimes(1);
    expect(mutate).toHaveBeenCalledWith(
      expect.objectContaining({ code: 'SH.600000', kline_type: 'K_DAY' }),
      expect.any(Object),
    );
  });

  it('无 symbol 时计算按钮被禁用', () => {
    renderWithProviders(<SmartContextPanel domain="factor" symbol="" />);
    const btn = screen.getByRole('button', { name: '计算IC/IR' });
    expect(btn).toBeDisabled();
  });

  it('bestFactors 数据返回后渲染 TOP 排名', () => {
    mockUseBestFactors.mockReturnValue({ ...idleMutation, data: bestData, isSuccess: true });
    renderWithProviders(<SmartContextPanel domain="factor" symbol="SH.600000" />);
    expect(screen.getByText('TOP 因子排名')).toBeInTheDocument();
    expect(screen.getByText('A_mom')).toBeInTheDocument();
  });

  it('fullEvaluation 数据返回后渲染综合评价卡片', () => {
    mockUseFactorFullEvaluation.mockReturnValue({
      ...idleMutation,
      data: fullEvalData,
      isSuccess: true,
    });
    renderWithProviders(<SmartContextPanel domain="factor" symbol="SH.600000" />);
    expect(screen.getByText('综合评价')).toBeInTheDocument();
    expect(screen.getByText('IC 均值')).toBeInTheDocument();
    expect(screen.getByText('IR 比率')).toBeInTheDocument();
    // ic_mean = (0.06 + -0.02) / 2 = 0.02 → toFixed(3) = 0.020
    expect(screen.getByText('0.020')).toBeInTheDocument();
  });
});
