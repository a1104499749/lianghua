/**
 * portfolio 领域组件测试
 *
 * 覆盖：
 *   - HoldingsPanel 持仓列表 / 点击切换 symbol / 空状态 / 加载/错误
 *   - TradesPanel 成交记录 / 筛选 / 汇总 / 同步
 *   - SmartContextPanel Tab 切换（持仓明细 ↔ 交易记录）/ 同步操作
 *
 * mock 策略：领域 hooks / 全局 store / orval 生成 hooks 全部替换，避免真实网络。
 */
import { fireEvent, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { renderWithProviders } from '@/test/testUtils';
import { HoldingsPanel } from '../components/HoldingsPanel';
import { SmartContextPanel } from '../components/SmartContextPanel';
import { TradesPanel } from '../components/TradesPanel';
import type { PortfolioStatus, Position, Trade, TradesSummary } from '../types';

// ---- hoisted mocks（vi.mock 工厂在 import 之前执行，需用 vi.hoisted 共享引用） ----
const m = vi.hoisted(() => {
  const setCurrentSymbol = vi.fn();
  const addNotification = vi.fn();
  const clearNotifications = vi.fn();
  const markNotificationRead = vi.fn();
  const globalState = { currentSymbol: '', setCurrentSymbol };
  const appState = {
    wsStatus: 'connected' as const,
    systemProgress: {} as Record<string, unknown>,
    notifications: [] as unknown[],
    unreadCount: () => 0,
    markNotificationRead,
  };
  const useAppStoreMock = Object.assign(
    vi.fn((selector: (s: typeof appState) => unknown) => selector(appState)),
    { getState: () => ({ addNotification, clearNotifications }) },
  );
  return {
    usePositions: vi.fn(),
    usePortfolioStatus: vi.fn(),
    useTrades: vi.fn(),
    useTradesSummary: vi.fn(),
    useSubmitOrder: vi.fn(),
    useSyncStatements: vi.fn(),
    useMarketDataSnapshot: vi.fn(),
    useGetHealthSnapshot: vi.fn(),
    useGetAlerts: vi.fn(),
    globalState,
    setCurrentSymbol,
    useAppStoreMock,
    addNotification,
    clearNotifications,
  };
});

vi.mock('../hooks', () => ({
  usePositions: (...a: unknown[]) => m.usePositions(...a),
  usePortfolioStatus: (...a: unknown[]) => m.usePortfolioStatus(...a),
  useTrades: (...a: unknown[]) => m.useTrades(...a),
  useTradesSummary: (...a: unknown[]) => m.useTradesSummary(...a),
  useSubmitOrder: (...a: unknown[]) => m.useSubmitOrder(...a),
  useSyncStatements: (...a: unknown[]) => m.useSyncStatements(...a),
}));

// HoldingsPanel 直接从源文件导入 usePositions，需单独 mock 源模块
vi.mock('@domains/portfolio/hooks/usePortfolio', () => ({
  usePositions: (...a: unknown[]) => m.usePositions(...a),
  usePortfolioStatus: (...a: unknown[]) => m.usePortfolioStatus(...a),
  useTrades: (...a: unknown[]) => m.useTrades(...a),
  useTradesSummary: (...a: unknown[]) => m.useTradesSummary(...a),
  useSubmitOrder: (...a: unknown[]) => m.useSubmitOrder(...a),
  useSyncStatements: (...a: unknown[]) => m.useSyncStatements(...a),
}));

vi.mock('@domains/market-data/hooks/useMarketDataSnapshot', () => ({
  useMarketDataSnapshot: (...a: unknown[]) => m.useMarketDataSnapshot(...a),
}));

vi.mock('@shared/store/useGlobalStore', () => ({
  useGlobalStore: (selector: (s: typeof m.globalState) => unknown) => selector(m.globalState),
}));

vi.mock('@shared/store/useAppStore', () => ({
  useAppStore: m.useAppStoreMock,
}));

vi.mock('@infrastructure/api/generated/lianghuaQuantAPI', () => ({
  useGetHealthSnapshotApiV1DataHealthHealthGet: (...a: unknown[]) => m.useGetHealthSnapshot(...a),
  useGetAlertsApiV1DataHealthAlertsGet: (...a: unknown[]) => m.useGetAlerts(...a),
}));

// ---- fixtures ----
const positions: Position[] = [
  {
    code: 'SH.600000',
    name: '浦发银行',
    shares: 1000,
    available_shares: 1000,
    entry_price: 10.0,
    current_price: 11.0,
    market_value: 11000,
    unrealized_pnl: 1000,
    unrealized_pnl_pct: 10,
    realized_pnl: 0,
    side: 'long',
  },
  {
    code: 'SZ.000002',
    name: '万科A',
    shares: 500,
    available_shares: 500,
    entry_price: 9.0,
    current_price: 8.5,
    market_value: 4250,
    unrealized_pnl: -250,
    unrealized_pnl_pct: -5.56,
    realized_pnl: 0,
    side: 'long',
  },
];

const trades: Trade[] = [
  {
    trade_id: 't1',
    order_id: 'o1',
    code: 'SH.600000',
    name: '浦发银行',
    side: 'buy',
    business_type: '买入',
    price: 10.0,
    shares: 1000,
    amount: 10000,
    timestamp: '2026-06-20T10:00:00',
    settle_date: '20260620',
    commission: 5,
    stamp_tax: 0,
    transfer_fee: 0,
    cash_flow: -10005,
  },
];

const summary: TradesSummary = {
  total_count: 1,
  by_type: [{ type: 'buy', count: 1 }],
  by_stock: [{ code: 'SH.600000', name: '浦发银行', count: 1, buy_amount: 10000, sell_amount: 0 }],
  date_range: { start: '2026-06-20', end: '2026-06-20' },
};

const status: PortfolioStatus = {
  cash_available: 100000,
  cash_frozen: 0,
  cash_total: 100000,
  position_count: 2,
  market_value: 15250,
  total_value: 115250,
  realized_pnl: 0,
  unrealized_pnl: 750,
  total_pnl: 750,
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

beforeEach(() => {
  vi.clearAllMocks();
  m.globalState.currentSymbol = '';
  m.usePositions.mockReturnValue({ data: positions, isLoading: false, error: null });
  m.usePortfolioStatus.mockReturnValue({ data: status, isLoading: false, error: null });
  m.useTrades.mockReturnValue({ data: trades, isLoading: false, error: null, refetch: vi.fn() });
  m.useTradesSummary.mockReturnValue({ data: summary });
  m.useSubmitOrder.mockReturnValue({ ...idleMutation });
  m.useSyncStatements.mockReturnValue({ ...idleMutation });
  m.useMarketDataSnapshot.mockReturnValue({ snapshotMap: {} });
  m.useGetHealthSnapshot.mockReturnValue({ data: undefined });
  m.useGetAlerts.mockReturnValue({ data: undefined });
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe('portfolio / HoldingsPanel', () => {
  it('渲染持仓标题与持仓数量', () => {
    renderWithProviders(<HoldingsPanel />);
    expect(screen.getByText('持仓')).toBeInTheDocument();
    // 计数 (2)
    expect(screen.getByText('(2)')).toBeInTheDocument();
  });

  it('渲染持仓行（名称 + 股数 @ 成本价）', () => {
    renderWithProviders(<HoldingsPanel />);
    expect(screen.getByText('浦发银行')).toBeInTheDocument();
    expect(screen.getByText('万科A')).toBeInTheDocument();
    expect(screen.getByText(/1000 股 @ 10\.00/)).toBeInTheDocument();
  });

  it('点击持仓行触发 setCurrentSymbol', () => {
    renderWithProviders(<HoldingsPanel />);
    fireEvent.click(screen.getByText('浦发银行'));
    expect(m.setCurrentSymbol).toHaveBeenCalledWith('SH.600000');
  });

  it('无持仓时显示空状态', () => {
    m.usePositions.mockReturnValue({ data: [], isLoading: false, error: null });
    renderWithProviders(<HoldingsPanel />);
    expect(screen.getByText('暂无持仓')).toBeInTheDocument();
  });

  it('加载中显示加载提示', () => {
    m.usePositions.mockReturnValue({ data: undefined, isLoading: true, error: null });
    renderWithProviders(<HoldingsPanel />);
    expect(screen.getByText('加载中...')).toBeInTheDocument();
  });

  it('加载失败显示错误提示', () => {
    m.usePositions.mockReturnValue({ data: undefined, isLoading: false, error: new Error('pos boom') });
    renderWithProviders(<HoldingsPanel />);
    expect(screen.getByText(/加载失败：pos boom/)).toBeInTheDocument();
  });
});

describe('portfolio / TradesPanel', () => {
  it('渲染成交记录标题与计数', () => {
    renderWithProviders(<TradesPanel />);
    expect(screen.getByText('成交记录')).toBeInTheDocument();
    expect(screen.getByText('(1)')).toBeInTheDocument();
  });

  it('渲染成交行（名称 + 代码 + 方向）', () => {
    renderWithProviders(<TradesPanel />);
    expect(screen.getAllByText('浦发银行').length).toBeGreaterThan(0);
    expect(screen.getByText('SH.600000')).toBeInTheDocument();
    expect(screen.getByText('买入')).toBeInTheDocument();
  });

  it('筛选输入框过滤成交记录', () => {
    renderWithProviders(<TradesPanel />);
    const input = screen.getByPlaceholderText(/筛选代码 \/ 名称 \/ 业务类型/) as HTMLInputElement;
    fireEvent.change(input, { target: { value: '万科' } });
    // 浦发银行 不再匹配
    expect(screen.queryByText('浦发银行')).not.toBeInTheDocument();
    expect(screen.getByText('未找到匹配记录')).toBeInTheDocument();
  });

  it('汇总统计在 total_count > 0 时渲染', () => {
    renderWithProviders(<TradesPanel />);
    expect(screen.getByText('总成交')).toBeInTheDocument();
    expect(screen.getByText('1 笔')).toBeInTheDocument();
    expect(screen.getByText('买入金额')).toBeInTheDocument();
  });

  it('点击同步按钮触发 syncStatements mutate', () => {
    const mutate = vi.fn();
    m.useSyncStatements.mockReturnValue({ ...idleMutation, mutate });
    renderWithProviders(<TradesPanel />);
    fireEvent.click(screen.getByTitle('从对账单同步'));
    expect(mutate).toHaveBeenCalledTimes(1);
  });
});

describe('portfolio / SmartContextPanel', () => {
  it('渲染标题与默认持仓 Tab（快速下单可见）', () => {
    renderWithProviders(<SmartContextPanel domain="portfolio" symbol="SH.600000" />);
    expect(screen.getByText('投资组合')).toBeInTheDocument();
    // 持仓 Tab 默认激活 → 快速下单区块可见
    expect(screen.getByText('快速下单')).toBeInTheDocument();
    // 交易 Tab 特有的周期筛选默认不可见
    expect(screen.queryByText('近一周')).not.toBeInTheDocument();
  });

  it('点击交易记录 Tab 切换到成交视图', () => {
    renderWithProviders(<SmartContextPanel domain="portfolio" symbol="SH.600000" />);
    // 默认持仓 Tab：快速下单可见
    expect(screen.getByText('快速下单')).toBeInTheDocument();
    // 点击「交易记录」Tab（两个 Tab 按钮中第二个）
    fireEvent.click(screen.getByRole('button', { name: '交易记录' }));
    // 切换后：交易周期筛选 + 同步按钮出现，快速下单消失
    expect(screen.getByText('近一周')).toBeInTheDocument();
    expect(screen.queryByText('快速下单')).not.toBeInTheDocument();
  });

  it('持仓 Tab 渲染资产概览（总资产/市值/可用现金）', () => {
    renderWithProviders(<SmartContextPanel domain="portfolio" symbol="SH.600000" />);
    expect(screen.getByText('总资产')).toBeInTheDocument();
    expect(screen.getByText('市值')).toBeInTheDocument();
    expect(screen.getByText('可用现金')).toBeInTheDocument();
  });

  it('持仓行点击触发 setCurrentSymbol', () => {
    renderWithProviders(<SmartContextPanel domain="portfolio" symbol="SH.600000" />);
    fireEvent.click(screen.getByText('浦发银行'));
    expect(m.setCurrentSymbol).toHaveBeenCalledWith('SH.600000');
  });
});
