/**
 * monitor 领域组件测试
 *
 * 覆盖：
 *   - FeatureContent 告警统计 / 规则列表 / 实时告警 Feed
 *   - SmartContextPanel 关键指标 / 今日触发 TOP3
 */
import type { FeatureContentProps } from '@shared/config/featureContentRegistry';
import { fireEvent, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { renderWithProviders } from '@/test/testUtils';
import { FeatureContent } from '../components/FeatureContent';
import { SmartContextPanel } from '../components/SmartContextPanel';
import type { AlertLog, AlertRule, AlertStats } from '../types';

// ---- mock hooks ----
const mockUseAlertStats = vi.fn();
const mockUseAlertRules = vi.fn();
const mockUseAlertLogs = vi.fn();
vi.mock('../hooks', () => ({
  useAlertStats: (...args: unknown[]) => mockUseAlertStats(...args),
  useAlertRules: (...args: unknown[]) => mockUseAlertRules(...args),
  useAlertLogs: (...args: unknown[]) => mockUseAlertLogs(...args),
  useCreateAlertRule: vi.fn(),
  useDetectAnomaly: vi.fn(),
}));

// ---- fixtures ----
const statsData: AlertStats = {
  total_rules: 10,
  enabled_rules: 7,
  today_triggers: 3,
  total_triggers: 42,
};

const rulesData = {
  rules: [
    {
      rule_id: 'r1',
      code: 'SH.600000',
      rule_type: 'price_above' as const,
      rule_name: '突破10元',
      threshold: 10.0,
      enabled: true,
    },
    {
      rule_id: 'r2',
      code: 'SH.600000',
      rule_type: 'rsi_oversold' as const,
      rule_name: 'RSI超卖',
      threshold: 30,
      enabled: false,
    },
  ] as AlertRule[],
  count: 2,
};

const logsData = {
  logs: [
    {
      log_id: 'l1',
      rule_id: 'r1',
      rule_name: '突破10元',
      code: 'SH.600000',
      trigger_time: '2026-06-26T10:30:00',
      trigger_price: 10.5,
    },
  ] as AlertLog[],
  count: 1,
};

const defaultProps: FeatureContentProps = { domain: 'monitor', symbol: 'SH.600000' };

beforeEach(() => {
  vi.clearAllMocks();
  mockUseAlertStats.mockReturnValue({ data: statsData, isLoading: false, error: null });
  mockUseAlertRules.mockReturnValue({ data: rulesData, isLoading: false, error: null });
  mockUseAlertLogs.mockReturnValue({ data: logsData, isLoading: false, error: null });
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe('monitor / FeatureContent', () => {
  it('渲染标题与统计卡片', () => {
    renderWithProviders(<FeatureContent {...defaultProps} />);
    expect(screen.getByText('告警与监控')).toBeInTheDocument();
    expect(screen.getByText('总规则')).toBeInTheDocument();
    expect(screen.getByText('10')).toBeInTheDocument();
    expect(screen.getByText('3')).toBeInTheDocument(); // today_triggers
  });

  it('渲染告警规则列表', () => {
    renderWithProviders(<FeatureContent {...defaultProps} />);
    // 规则名同时出现在规则列表与告警 Feed 中 → 使用 getAllByText
    expect(screen.getAllByText('突破10元').length).toBeGreaterThan(0);
    expect(screen.getByText('RSI超卖')).toBeInTheDocument();
    // 启用/暂停 标签（'启用' 同时出现在统计卡片与规则徽标中 → 用 getAllByText）
    expect(screen.getAllByText('启用').length).toBeGreaterThan(0);
    expect(screen.getByText('暂停')).toBeInTheDocument();
  });

  it('渲染实时告警 Feed', () => {
    renderWithProviders(<FeatureContent {...defaultProps} />);
    expect(screen.getByText('实时告警 Feed')).toBeInTheDocument();
    expect(screen.getByText('@10.50')).toBeInTheDocument();
  });

  it('规则加载失败显示错误提示', () => {
    mockUseAlertRules.mockReturnValue({ data: undefined, isLoading: false, error: new Error('boom') });
    renderWithProviders(<FeatureContent {...defaultProps} />);
    expect(screen.getAllByText(/加载失败：boom/).length).toBeGreaterThan(0);
  });

  it('无规则时显示空状态', () => {
    mockUseAlertRules.mockReturnValue({ data: { rules: [], count: 0 }, isLoading: false, error: null });
    renderWithProviders(<FeatureContent {...defaultProps} />);
    expect(screen.getByText('暂无告警规则')).toBeInTheDocument();
  });
});

describe('monitor / SmartContextPanel', () => {
  it('渲染关键指标三宫格', () => {
    renderWithProviders(<SmartContextPanel domain="monitor" symbol="SH.600000" />);
    expect(screen.getByText('告警仪表盘')).toBeInTheDocument();
    expect(screen.getByText('总规则')).toBeInTheDocument();
    expect(screen.getByText('启用')).toBeInTheDocument();
    expect(screen.getByText('今日触发')).toBeInTheDocument();
  });

  it('渲染今日触发 TOP3 日志', () => {
    renderWithProviders(<SmartContextPanel domain="monitor" symbol="SH.600000" />);
    expect(screen.getByText('今日触发 TOP3')).toBeInTheDocument();
    expect(screen.getByText('突破10元')).toBeInTheDocument();
  });

  it('点击新建规则按钮触发 onAction', () => {
    const onAction = vi.fn();
    renderWithProviders(<SmartContextPanel domain="monitor" symbol="SH.600000" onAction={onAction} />);
    fireEvent.click(screen.getByRole('button', { name: '新建规则' }));
    expect(onAction).toHaveBeenCalledWith('create-alert-rule', expect.objectContaining({ symbol: 'SH.600000' }));
  });

  it('统计加载失败显示错误提示', () => {
    mockUseAlertStats.mockReturnValue({ data: undefined, isLoading: false, error: new Error('stats boom') });
    renderWithProviders(<SmartContextPanel domain="monitor" symbol="SH.600000" />);
    expect(screen.getByText(/加载失败：stats boom/)).toBeInTheDocument();
  });
});
