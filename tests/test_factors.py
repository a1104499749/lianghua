"""
因子计算框架测试用例

测试内容:
- 因子基类和注册表
- 技术因子计算正确性
- 因子分析功能 (IC / 分层回测)
- 多因子选股功能
"""

import sys
import os
import unittest
import numpy as np
import pandas as pd
from datetime import datetime, timedelta

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from factors.base import BaseFactor
from factors.technical import (
    MomentumFactor,
    ReverseFactor,
    VolatilityFactor,
    ATRFactor,
    TurnoverFactor,
    VolumeFactor,
    RSIFactor,
    MACDFactor,
    KDJFactor,
    BollingerFactor,
)
from factors.fundamental import (
    PEFactor,
    PBFactor,
    PSFactor,
    ROEFactor,
    ROAFactor,
    RevenueGrowthFactor,
    ProfitGrowthFactor,
    DividendYieldFactor,
)
from factors.analyzer import FactorAnalyzer
from factors.stock_picker import MultiFactorPicker
from factors import FACTOR_REGISTRY, get_factor_by_name, list_available_factors


def create_sample_ohlcv(n: int = 200, seed: int = 42) -> pd.DataFrame:
    """创建模拟 OHLCV 数据

    Args:
        n: 数据行数
        seed: 随机种子

    Returns:
        pd.DataFrame: 包含 open, high, low, close, volume, turnover, turnover_rate 列
    """
    np.random.seed(seed)

    dates = pd.date_range(start='2023-01-01', periods=n, freq='B')
    base_price = 20.0

    # 模拟随机游走价格
    returns = np.random.normal(0.0005, 0.02, n)
    close = base_price * np.cumprod(1 + returns)

    # 从 close 生成 OHLC
    daily_range = np.abs(np.random.normal(0.01, 0.005, n))
    high = close * (1 + daily_range)
    low = close * (1 - daily_range)
    open_price = close * (1 + np.random.normal(0, 0.005, n))

    # 成交量和换手率
    volume = np.random.randint(1000000, 50000000, n).astype(float)
    turnover_rate = np.random.uniform(0.5, 10.0, n)
    turnover = close * volume

    df = pd.DataFrame({
        'time_key': dates,
        'open': open_price,
        'high': high,
        'low': low,
        'close': close,
        'volume': volume,
        'turnover': turnover,
        'turnover_rate': turnover_rate,
    }, index=dates)

    return df


class TestBaseFactor(unittest.TestCase):
    """测试因子基类"""

    def test_base_factor_is_abstract(self):
        """BaseFactor 不能直接实例化"""
        with self.assertRaises(TypeError):
            BaseFactor()

    def test_factor_repr(self):
        """测试因子的 repr"""
        factor = MomentumFactor(n=5)
        self.assertIn('MomentumFactor', repr(factor))
        self.assertIn('momentum_5', repr(factor))


class TestTechnicalFactors(unittest.TestCase):
    """测试技术因子"""

    def setUp(self):
        """创建测试数据"""
        self.df = create_sample_ohlcv(200)

    def test_momentum_factor(self):
        """测试动量因子"""
        factor = MomentumFactor(n=5)
        result = factor.calculate(self.df)

        self.assertIsInstance(result, pd.Series)
        self.assertEqual(len(result), len(self.df))
        self.assertEqual(factor.get_name(), 'momentum_5')
        self.assertEqual(factor.get_category(), 'technical')

        # 前5个值应为NaN
        self.assertTrue(result.iloc[:5].isna().all())
        # 后续值应有有效值
        self.assertTrue(result.iloc[10:].notna().any())

    def test_reverse_factor(self):
        """测试反转因子"""
        factor = ReverseFactor(n=5)
        result = factor.calculate(self.df)
        momentum = MomentumFactor(n=5).calculate(self.df)

        # 反转因子 = -动量
        valid = result.notna() & momentum.notna()
        np.testing.assert_array_almost_equal(
            result[valid].values, -momentum[valid].values, decimal=10
        )

    def test_volatility_factor(self):
        """测试波动率因子"""
        factor = VolatilityFactor(n=20)
        result = factor.calculate(self.df)

        self.assertEqual(factor.get_name(), 'volatility_20')
        # 波动率应为非负值
        valid = result.dropna()
        self.assertTrue((valid >= 0).all())

    def test_atr_factor(self):
        """测试ATR因子"""
        factor = ATRFactor(n=14)
        result = factor.calculate(self.df)

        self.assertEqual(factor.get_name(), 'atr_14')
        # ATR / close 应为非负值
        valid = result.dropna()
        self.assertTrue((valid >= 0).all())

    def test_turnover_factor(self):
        """测试换手率因子"""
        factor = TurnoverFactor(n=5)
        result = factor.calculate(self.df)

        self.assertEqual(factor.get_name(), 'turnover_5')
        valid = result.dropna()
        self.assertTrue(len(valid) > 0)

    def test_volume_factor(self):
        """测试量比因子"""
        factor = VolumeFactor(n=5)
        result = factor.calculate(self.df)

        self.assertEqual(factor.get_name(), 'volume_5')
        valid = result.dropna()
        self.assertTrue((valid > 0).all())

    def test_rsi_factor(self):
        """测试RSI因子"""
        factor = RSIFactor(n=14)
        result = factor.calculate(self.df)

        self.assertEqual(factor.get_name(), 'rsi_14')
        valid = result.dropna()
        # RSI 应在 [0, 100] 范围内
        self.assertTrue((valid >= 0).all())
        self.assertTrue((valid <= 100).all())

    def test_macd_factor(self):
        """测试MACD因子"""
        factor = MACDFactor()
        result = factor.calculate(self.df)

        self.assertEqual(factor.get_name(), 'macd')
        self.assertEqual(factor.get_category(), 'technical')

    def test_kdj_factor(self):
        """测试KDJ因子"""
        factor = KDJFactor()
        result = factor.calculate(self.df)

        self.assertEqual(factor.get_name(), 'kdj')
        valid = result.dropna()
        self.assertTrue(len(valid) > 0)

    def test_bollinger_factor(self):
        """测试布林带因子"""
        factor = BollingerFactor(n=20)
        result = factor.calculate(self.df)

        self.assertEqual(factor.get_name(), 'bollinger_20')
        valid = result.dropna()
        # 布林带位置通常在 0~1 之间，但可能突破
        self.assertTrue(len(valid) > 0)

    def test_all_factors_return_series(self):
        """所有技术因子应返回 pd.Series"""
        factors = [
            MomentumFactor(5), ReverseFactor(5), VolatilityFactor(20),
            ATRFactor(14), TurnoverFactor(5), VolumeFactor(5),
            RSIFactor(14), MACDFactor(), KDJFactor(), BollingerFactor(20)
        ]
        for factor in factors:
            result = factor.calculate(self.df)
            self.assertIsInstance(result, pd.Series, f"{factor.get_name()} 应返回 pd.Series")


class TestFundamentalFactors(unittest.TestCase):
    """测试基本面因子（占位）"""

    def test_fundamental_not_implemented(self):
        """基本面因子应抛出 NotImplementedError"""
        df = create_sample_ohlcv(50)
        factors = [
            PEFactor(), PBFactor(), PSFactor(),
            ROEFactor(), ROAFactor(),
            RevenueGrowthFactor(), ProfitGrowthFactor(), DividendYieldFactor(),
        ]
        for factor in factors:
            with self.assertRaises(NotImplementedError, msg=f"{factor.get_name()} 应抛出 NotImplementedError"):
                factor.calculate(df)

    def test_fundamental_metadata(self):
        """基本面因子应有正确的元数据"""
        pe = PEFactor()
        self.assertEqual(pe.get_name(), 'pe')
        self.assertEqual(pe.get_category(), 'fundamental')
        self.assertTrue(len(pe.get_description()) > 0)


class TestFactorAnalyzer(unittest.TestCase):
    """测试因子分析工具"""

    def setUp(self):
        """创建测试数据"""
        self.df = create_sample_ohlcv(200)
        self.factor = MomentumFactor(n=5)
        self.analyzer = FactorAnalyzer(self.factor)

    def test_calculate_ic(self):
        """测试IC计算"""
        ic_series = self.analyzer.calculate_ic(self.df, forward_days=5)

        self.assertIsInstance(ic_series, pd.Series)
        self.assertEqual(len(ic_series), len(self.df))

        # IC 应有有效值
        valid = ic_series.dropna()
        self.assertTrue(len(valid) > 0)

    def test_calculate_ic_ir(self):
        """测试IC_IR计算"""
        ic_series = self.analyzer.calculate_ic(self.df, forward_days=5)
        ic_ir = self.analyzer.calculate_ic_ir(ic_series)

        self.assertIsInstance(ic_ir, float)

    def test_ic_ir_with_constant(self):
        """常数IC序列的IC_IR应为0"""
        constant_ic = pd.Series([0.05] * 100)
        ic_ir = self.analyzer.calculate_ic_ir(constant_ic)
        self.assertEqual(ic_ir, 0.0)

    def test_layer_backtest(self):
        """测试分层回测"""
        result = self.analyzer.layer_backtest(self.df, n_groups=5, forward_days=5)

        self.assertIsInstance(result, pd.DataFrame)
        if not result.empty:
            self.assertIn('group', result.columns)
            self.assertIn('mean_return', result.columns)
            self.assertIn('annual_return', result.columns)
            self.assertTrue(len(result) <= 5)

    def test_factor_decay(self):
        """测试因子衰减分析"""
        result = self.analyzer.factor_decay(self.df, max_days=10, step=1)

        self.assertIsInstance(result, pd.DataFrame)
        if not result.empty:
            self.assertIn('forward_days', result.columns)
            self.assertIn('ic_mean', result.columns)
            self.assertIn('ic_ir', result.columns)

    def test_correlation_matrix(self):
        """测试因子相关性矩阵"""
        factors = [MomentumFactor(5), VolatilityFactor(20), RSIFactor(14)]
        corr = FactorAnalyzer.correlation_matrix(self.df, factors)

        self.assertIsInstance(corr, pd.DataFrame)
        if not corr.empty:
            # 对角线应为1
            for name in corr.columns:
                self.assertAlmostEqual(corr.loc[name, name], 1.0, places=5)


class TestMultiFactorPicker(unittest.TestCase):
    """测试多因子选股器"""

    def setUp(self):
        """创建测试数据"""
        self.df = create_sample_ohlcv(200)
        self.picker = MultiFactorPicker()

    def test_add_factor(self):
        """测试添加因子"""
        self.picker.add_factor(MomentumFactor(5), weight=1.0)
        self.assertEqual(len(self.picker.factors), 1)

    def test_remove_factor(self):
        """测试移除因子"""
        self.picker.add_factor(MomentumFactor(5), weight=1.0)
        self.picker.remove_factor('momentum_5')
        self.assertEqual(len(self.picker.factors), 0)

    def test_remove_nonexistent_factor(self):
        """移除不存在的因子应报错"""
        with self.assertRaises(KeyError):
            self.picker.remove_factor('nonexistent')

    def test_calculate_composite_score(self):
        """测试综合得分计算"""
        self.picker.add_factor(MomentumFactor(5), weight=1.0)
        self.picker.add_factor(VolatilityFactor(20), weight=-0.5)

        score = self.picker.calculate_composite_score(self.df)
        self.assertIsInstance(score, pd.Series)
        self.assertEqual(len(score), len(self.df))

    def test_pick_stocks(self):
        """测试选股"""
        self.picker.add_factor(MomentumFactor(5), weight=1.0)
        self.picker.add_factor(RSIFactor(14), weight=-0.3)

        indices = self.picker.pick_stocks(self.df, n_stocks=5)
        self.assertIsInstance(indices, list)
        self.assertTrue(len(indices) <= 5)

    def test_pick_top_stocks(self):
        """测试多股票截面选股"""
        stock_data = {}
        for i in range(5):
            code = f'SH.60000{i}'
            stock_data[code] = create_sample_ohlcv(100, seed=i + 10)

        self.picker.add_factor(MomentumFactor(5), weight=1.0)
        picks = self.picker.pick_top_stocks(stock_data, n_stocks=3)

        self.assertIsInstance(picks, list)
        self.assertTrue(len(picks) <= 3)
        if picks:
            self.assertIn('code', picks[0])
            self.assertIn('score', picks[0])

    def test_calculate_factor_exposure(self):
        """测试因子暴露度计算"""
        self.picker.add_factor(MomentumFactor(5), weight=1.0)
        self.picker.add_factor(RSIFactor(14), weight=-0.3)

        exposures = self.picker.calculate_factor_exposure(self.df)
        self.assertIsInstance(exposures, dict)
        self.assertIn('momentum_5', exposures)
        self.assertIn('rsi_14', exposures)

    def test_list_factors(self):
        """测试列出已添加因子"""
        self.picker.add_factor(MomentumFactor(5), weight=1.0)
        self.picker.add_factor(RSIFactor(14), weight=-0.3)

        factors_list = self.picker.list_factors()
        self.assertEqual(len(factors_list), 2)


class TestFactorRegistry(unittest.TestCase):
    """测试因子注册表"""

    def test_registry_contains_technical_factors(self):
        """注册表应包含技术因子（V2 §1.2 命名规范：全大写 + 下划线）"""
        # 旧版名 → 新版名（V2 §1.2）
        # momentum_5 -> MA5 / ROC_5
        # rsi_14 -> RSI_14
        # macd -> MACD_DIF
        # volatility_20 -> STD_20
        expected = ['MA5', 'RSI_14', 'MACD_DIF', 'STD_20']
        for name in expected:
            self.assertIn(name, FACTOR_REGISTRY, f"注册表缺少 {name}")

    def test_get_factor_by_name(self):
        """通过名称获取因子"""
        factor = get_factor_by_name('momentum_5')
        self.assertIsInstance(factor, MomentumFactor)

    def test_get_unknown_factor(self):
        """获取未知因子应报错"""
        with self.assertRaises(ValueError):
            get_factor_by_name('nonexistent_factor')

    def test_list_available_factors(self):
        """列出所有可用因子"""
        factors = list_available_factors()
        self.assertIsInstance(factors, list)
        self.assertTrue(len(factors) > 10)

        # 每个因子应有 name, display_name, category
        for f in factors:
            self.assertIn('name', f)
            self.assertIn('category', f)


if __name__ == '__main__':
    unittest.main()
