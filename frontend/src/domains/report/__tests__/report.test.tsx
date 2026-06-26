/**
 * report 领域组件测试
 *
 * 覆盖：
 *   - FeatureContent 报告类型筛选 / 报告列表 / HTML 预览
 *   - SmartContextPanel 关键指标 / 最近生成 TOP3
 */
import type { FeatureContentProps } from '@shared/config/featureContentRegistry';
import { fireEvent, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { renderWithProviders } from '@/test/testUtils';
import { FeatureContent } from '../components/FeatureContent';
import { SmartContextPanel } from '../components/SmartContextPanel';
import type { ReportListResponse } from '../types';

// ---- mock hooks ----
const mockUseReportList = vi.fn();
const mockUseReportHtml = vi.fn();
vi.mock('../hooks', () => ({
  useReportList: (...args: unknown[]) => mockUseReportList(...args),
  useReportHtml: (...args: unknown[]) => mockUseReportHtml(...args),
  useGeneratePnlReport: vi.fn(),
  useGeneratePositionReport: vi.fn(),
  useGenerateTradeReport: vi.fn(),
}));

// ---- fixtures ----
const listData: ReportListResponse = {
  count: 2,
  reports: [
    {
      report_id: 'rep-1',
      report_type: 'pnl',
      title: '六月损益报告',
      created_at: '2026-06-26T10:00:00',
    },
    {
      report_id: 'rep-2',
      report_type: 'position',
      title: '持仓分析报告',
      created_at: '2026-06-25T09:00:00',
    },
  ],
};

const htmlData = {
  report_id: 'rep-1',
  html: '<html><body><h1>PnL Report</h1></body></html>',
};

const defaultProps: FeatureContentProps = { domain: 'report', symbol: 'SH.600000' };

beforeEach(() => {
  vi.clearAllMocks();
  mockUseReportList.mockReturnValue({ data: listData, isLoading: false, error: null });
  mockUseReportHtml.mockReturnValue({ data: undefined, isLoading: false, error: null });
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe('report / FeatureContent', () => {
  it('渲染标题与报告计数', () => {
    renderWithProviders(<FeatureContent {...defaultProps} />);
    expect(screen.getByText('报告库')).toBeInTheDocument();
    expect(screen.getByText(/共 2 份/)).toBeInTheDocument();
  });

  it('渲染报告类型筛选按钮', () => {
    renderWithProviders(<FeatureContent {...defaultProps} />);
    expect(screen.getByRole('button', { name: '全部' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'PnL' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '持仓' })).toBeInTheDocument();
  });

  it('渲染报告列表', () => {
    renderWithProviders(<FeatureContent {...defaultProps} />);
    expect(screen.getByText('六月损益报告')).toBeInTheDocument();
    expect(screen.getByText('持仓分析报告')).toBeInTheDocument();
  });

  it('点击报告项后调用 useReportHtml 并显示预览', () => {
    mockUseReportHtml.mockReturnValue({ data: htmlData, isLoading: false, error: null });
    renderWithProviders(<FeatureContent {...defaultProps} />);
    fireEvent.click(screen.getByText('六月损益报告'));
    expect(mockUseReportHtml).toHaveBeenCalledWith('rep-1');
    expect(screen.getByText('报告预览')).toBeInTheDocument();
    // 关闭预览按钮存在
    expect(screen.getByLabelText('关闭预览')).toBeInTheDocument();
  });

  it('报告列表为空时显示空状态', () => {
    mockUseReportList.mockReturnValue({ data: { reports: [], count: 0 }, isLoading: false, error: null });
    renderWithProviders(<FeatureContent {...defaultProps} />);
    expect(screen.getByText('暂无报告')).toBeInTheDocument();
  });
});

describe('report / SmartContextPanel', () => {
  it('渲染关键指标四宫格（总报告/PnL/持仓/交易）', () => {
    renderWithProviders(<SmartContextPanel domain="report" symbol="SH.600000" />);
    expect(screen.getByText('报告库')).toBeInTheDocument();
    expect(screen.getByText('总报告')).toBeInTheDocument();
    expect(screen.getByText('PnL')).toBeInTheDocument();
    // 总报告数 = 2
    expect(screen.getByText('2')).toBeInTheDocument();
  });

  it('渲染最近生成 TOP3', () => {
    renderWithProviders(<SmartContextPanel domain="report" symbol="SH.600000" />);
    expect(screen.getByText('最近生成 TOP3')).toBeInTheDocument();
    expect(screen.getByText('六月损益报告')).toBeInTheDocument();
  });

  it('列表加载失败显示错误提示', () => {
    mockUseReportList.mockReturnValue({ data: undefined, isLoading: false, error: new Error('list boom') });
    renderWithProviders(<SmartContextPanel domain="report" symbol="SH.600000" />);
    expect(screen.getByText(/加载失败：list boom/)).toBeInTheDocument();
  });

  it('点击查看报告按钮触发 onAction', () => {
    const onAction = vi.fn();
    renderWithProviders(<SmartContextPanel domain="report" symbol="SH.600000" onAction={onAction} />);
    fireEvent.click(screen.getByRole('button', { name: '查看报告' }));
    expect(onAction).toHaveBeenCalledWith('navigate-to-domain', expect.objectContaining({ domain: 'report' }));
  });
});
