"""
风控模块测试
测试止损、止盈、仓位管理、回撤控制等功能
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import pandas as pd
import numpy as np
from risk import RiskManager, RiskConfig, RiskAction
from risk.stop_loss import FixedStopLoss, TrailingStopLoss, ATRStopLoss, TimeStopLoss
from risk.take_profit import FixedTakeProfit, TrailingTakeProfit, PartialTakeProfit
from risk.position_sizer import FixedPositionSizer, KellyPositionSizer, VolatilityPositionSizer
from risk.drawdown_control import DrawdownController
from risk.concentration import ConcentrationController
from risk.metrics import RiskMetrics


def test_stop_loss():
    """测试止损策略"""
    print("\n=== 测试止损策略 ===")

    # 固定止损
    sl = FixedStopLoss(0.05)
    triggered, reason = sl.check(100, 94, 105, 5)
    print(f"固定止损(亏损6%): triggered={triggered}, reason={reason}")
    assert triggered == True

    triggered, reason = sl.check(100, 96, 105, 5)
    print(f"固定止损(亏损4%): triggered={triggered}, reason={reason}")
    assert triggered == False

    # 移动止损: 从最高点回撤3%触发
    tsl = TrailingStopLoss(0.03)
    triggered, reason = tsl.check(100, 97, 110, 5)
    print(f"移动止损(从110跌到97,回撤11.8%): triggered={triggered}, reason={reason}")
    assert triggered == True

    triggered, reason = tsl.check(100, 108, 110, 5)
    print(f"移动止损(从110跌到108,回撤1.8%): triggered={triggered}, reason={reason}")
    assert triggered == False

    # 时间止损
    time_sl = TimeStopLoss(10, 0.02)
    triggered, reason = time_sl.check(100, 101, 105, 15)
    print(f"时间止损(持仓15天,盈利1%): triggered={triggered}, reason={reason}")
    assert triggered == True

    print("止损策略测试通过 ✓")


def test_take_profit():
    """测试止盈策略"""
    print("\n=== 测试止盈策略 ===")

    # 固定止盈
    tp = FixedTakeProfit(0.10)
    action, reason = tp.check(100, 112, 115, 100)
    print(f"固定止盈(盈利12%): action={action}, reason={reason}")
    assert action == "close"

    action, reason = tp.check(100, 105, 110, 100)
    print(f"固定止盈(盈利5%): action={action}, reason={reason}")
    assert action == "hold"

    # 分批止盈
    ptp = PartialTakeProfit([0.05, 0.10, 0.15], [0.3, 0.3, 0.4])
    action, reason = ptp.check(100, 106, 110, 100)
    print(f"分批止盈(盈利6%): action={action}, reason={reason}")
    assert action == "reduce"

    print("止盈策略测试通过 ✓")


def test_position_sizer():
    """测试仓位管理"""
    print("\n=== 测试仓位管理 ===")

    # 固定仓位
    sizer = FixedPositionSizer(0.10)
    shares = sizer.calculate(1000000, 50)
    print(f"固定仓位(10%): shares={shares}")
    assert shares == 2000

    # 波动率仓位
    vol_sizer = VolatilityPositionSizer(0.02)
    market_data = pd.DataFrame({
        'close': [100 + i * 0.5 + np.random.randn() * 2 for i in range(30)]
    })
    shares = vol_sizer.calculate(1000000, 50, market_data)
    print(f"波动率仓位: shares={shares}")

    print("仓位管理测试通过 ✓")


def test_drawdown_control():
    """测试回撤控制"""
    print("\n=== 测试回撤控制 ===")

    dc = DrawdownController(max_drawdown_pct=0.15, consecutive_loss_limit=3, cooldown_days=5)

    # 模拟交易
    dates = pd.date_range('2024-01-01', periods=20)
    values = [1000000]

    for i in range(1, 20):
        # 模拟盈亏
        pnl = np.random.randn() * 10000
        values.append(values[-1] + pnl)
        dc.update(values[-1], dates[i])

        if i % 5 == 0:
            dc.on_trade_closed(pnl, dates[i])

    status = dc.get_status()
    print(f"最大回撤: {status['max_drawdown']*100:.2f}%")
    print(f"当前回撤: {status['current_drawdown']*100:.2f}%")
    print(f"连续亏损: {status['consecutive_losses']}")
    print(f"胜率: {status['win_rate']*100:.1f}%")

    print("回撤控制测试通过 ✓")


def test_risk_metrics():
    """测试风险指标计算"""
    print("\n=== 测试风险指标 ===")

    metrics = RiskMetrics()

    # 生成测试数据
    np.random.seed(42)
    returns = pd.Series(np.random.randn(252) * 0.02)

    all_metrics = metrics.calculate_all(returns)

    print(f"累计收益: {all_metrics['total_return']*100:.2f}%")
    print(f"年化收益: {all_metrics['annual_return']*100:.2f}%")
    print(f"年化波动: {all_metrics['annual_volatility']*100:.2f}%")
    print(f"夏普比率: {all_metrics['sharpe_ratio']:.4f}")
    print(f"索提诺比率: {all_metrics['sortino_ratio']:.4f}")
    print(f"卡尔马比率: {all_metrics['calmar_ratio']:.4f}")
    print(f"最大回撤: {all_metrics['max_drawdown']*100:.2f}%")
    print(f"VaR(95%): {all_metrics['var_95']*100:.2f}%")
    print(f"CVaR(95%): {all_metrics['cvar_95']*100:.2f}%")
    print(f"胜率: {all_metrics['win_rate']*100:.1f}%")
    print(f"盈亏比: {all_metrics['profit_factor']:.2f}")

    print("风险指标测试通过 ✓")


def test_risk_manager():
    """测试风险管理器"""
    print("\n=== 测试风险管理器 ===")

    config = RiskConfig(
        stop_loss_enabled=True,
        stop_loss_type='fixed',
        stop_loss_pct=0.05,
        take_profit_enabled=True,
        take_profit_type='fixed',
        take_profit_pct=0.10,
        position_sizer_type='fixed',
        fixed_position_pct=0.10,
        max_drawdown_pct=0.15,
    )

    rm = RiskManager(config)

    # 更新组合价值
    rm.update_portfolio(1000000, pd.Timestamp('2024-01-01'))

    # 测试开仓检查
    allowed, shares, reason = rm.check_entry(
        code='600519',
        name='贵州茅台',
        price=1800,
        shares=100,
        current_date=pd.Timestamp('2024-01-01')
    )
    print(f"开仓检查: allowed={allowed}, shares={shares}, reason={reason}")

    # 测试平仓检查
    action, reason = rm.check_exit(
        code='600519',
        current_price=1700,
        current_date=pd.Timestamp('2024-01-02')
    )
    print(f"平仓检查: action={action}, reason={reason}")

    # 测试交易关闭回调
    rm.on_trade_closed('600519', -5000, pd.Timestamp('2024-01-02'))

    status = rm.get_status()
    print(f"组合价值: {status['portfolio_value']}")
    print(f"持仓数量: {status['position_count']}")
    print(f"连续亏损: {status['consecutive_losses']}")

    print("风险管理器测试通过 ✓")


def test_integration():
    """测试策略集成"""
    print("\n=== 测试策略集成 ===")

    from strategies.base import BaseStrategy

    class TestStrategy(BaseStrategy):
        name = 'test'
        description = 'Test strategy'
        version = '1.0'

        def default_params(self):
            return {'fast': 5, 'slow': 20}

        def generate_signals(self, df):
            df['signal'] = 0
            df['ma_fast'] = df['close'].rolling(5).mean()
            df['ma_slow'] = df['close'].rolling(20).mean()
            df.loc[df['ma_fast'] > df['ma_slow'], 'signal'] = 1
            df.loc[df['ma_fast'] < df['ma_slow'], 'signal'] = -1
            return df

    # 创建测试数据
    np.random.seed(42)
    dates = pd.date_range('2024-01-01', periods=100)
    close = 100 + np.cumsum(np.random.randn(100) * 2)
    df = pd.DataFrame({
        'time_key': dates,
        'open': close - np.random.rand(100),
        'high': close + np.random.rand(100),
        'low': close - np.random.rand(100),
        'close': close,
        'volume': np.random.randint(1000, 10000, 100),
        'prev_close': np.roll(close, 1)
    })

    # 测试无风控回测
    strategy = TestStrategy()
    result = strategy.backtest(df, code='600519', name='贵州茅台',
                              apply_market_rules=False, enable_risk_management=False)
    print(f"无风控: trades={result['total_trades']}, return={result['total_return']*100:.2f}%")

    # 测试有风控回测
    risk_config = RiskConfig(
        stop_loss_enabled=True,
        stop_loss_type='fixed',
        stop_loss_pct=0.05,
        take_profit_enabled=True,
        take_profit_type='fixed',
        take_profit_pct=0.10
    )
    result2 = strategy.backtest(df, code='600519', name='贵州茅台',
                               apply_market_rules=False,
                               risk_config=risk_config, enable_risk_management=True)
    print(f"有风控: trades={result2['total_trades']}, return={result2['total_return']*100:.2f}%")
    print(f"风控触发: {result2['risk_management']['risk_triggered_count']}次")

    print("策略集成测试通过 ✓")


if __name__ == '__main__':
    print("=" * 50)
    print("风控模块测试")
    print("=" * 50)

    test_stop_loss()
    test_take_profit()
    test_position_sizer()
    test_drawdown_control()
    test_risk_metrics()
    test_risk_manager()
    test_integration()

    print("\n" + "=" * 50)
    print("所有测试通过! ✓")
    print("=" * 50)
