"""
Unit tests for stats_algorithms.py
Covers all 10 statistical algorithms
"""
import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta

# Import all 10 algorithms
from core.stats_algorithms import (
    compute_price_stats,
    compute_volume_stats,
    compute_change_stats,
    compute_turnover_stats,
    compute_price_volume_correlation,
    compute_capital_flow_stats,
    compute_risk_metrics,
    backtest_volume_spike,
    compute_support_resistance,
    compute_intraday_layered_stats,
    compute_all_basic_stats,
)


@pytest.fixture
def sample_kline_data():
    """Generate sample K-line data for testing"""
    np.random.seed(42)
    n = 100
    
    # Generate date range
    dates = [datetime.now() - timedelta(days=i) for i in range(n)]
    dates.reverse()
    
    # Generate price data with trend
    base_price = 100
    prices = base_price + np.cumsum(np.random.randn(n) * 2)
    
    data = {
        'time_key': dates,
        'open': prices + np.random.randn(n) * 0.5,
        'high': prices + np.abs(np.random.randn(n) * 2),
        'low': prices - np.abs(np.random.randn(n) * 2),
        'close': prices,
        'volume': np.random.randint(1000000, 10000000, n),
        'turnover': np.random.randint(10000000, 100000000, n),
        'turnover_rate': np.random.uniform(0.1, 5.0, n),
        'change_rate': np.random.uniform(-5, 5, n),
    }
    
    return pd.DataFrame(data)


@pytest.fixture
def sample_capital_flow_data():
    """Generate sample capital flow data for testing"""
    np.random.seed(42)
    n = 100
    
    data = {
        'time_key': [datetime.now() - timedelta(days=i) for i in range(n)],
        'super_inflow': np.random.randint(-10000000, 10000000, n),
        'big_inflow': np.random.randint(-10000000, 10000000, n),
        'mid_inflow': np.random.randint(-10000000, 10000000, n),
        'sml_inflow': np.random.randint(-10000000, 10000000, n),
    }
    
    return pd.DataFrame(data)


@pytest.fixture
def sample_intraday_data():
    """Generate sample 1-minute intraday data for testing"""
    np.random.seed(42)
    
    # Generate 5 trading days of 1-minute data
    dates = []
    base_date = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    
    for day in range(5):
        current_day = base_date - timedelta(days=day)
        # Morning session: 9:30-11:30 (120 minutes)
        for minute in range(120):
            dt = current_day.replace(hour=9, minute=30) + timedelta(minutes=minute)
            dates.append(dt)
        # Afternoon session: 13:00-15:00 (120 minutes)
        for minute in range(120):
            dt = current_day.replace(hour=13, minute=0) + timedelta(minutes=minute)
            dates.append(dt)
    
    dates.sort()
    n = len(dates)
    
    base_price = 100
    prices = base_price + np.cumsum(np.random.randn(n) * 0.1)
    
    data = {
        'time_key': dates,
        'open': prices + np.random.randn(n) * 0.05,
        'high': prices + np.abs(np.random.randn(n) * 0.2),
        'low': prices - np.abs(np.random.randn(n) * 0.2),
        'close': prices,
        'volume': np.random.randint(10000, 100000, n),
        'turnover': np.random.randint(100000, 1000000, n),
    }
    
    return pd.DataFrame(data)


class TestPriceStats:
    """Test P0: compute_price_stats"""
    
    def test_basic_structure(self, sample_kline_data):
        result = compute_price_stats(sample_kline_data)
        
        assert isinstance(result, dict)
        required_fields = [
            'current_price', 'avg_price', 'max_price', 'min_price',
            'price_std', 'price_median', 'price_range', 'range_return',
            'price_skew', 'price_kurtosis'
        ]
        
        for field in required_fields:
            assert field in result, f"Missing field: {field}"
    
    def test_price_range(self, sample_kline_data):
        result = compute_price_stats(sample_kline_data)
        
        assert result['max_price'] >= result['min_price']
        assert result['price_range'] == pytest.approx(result['max_price'] - result['min_price'])
    
    def test_current_price(self, sample_kline_data):
        result = compute_price_stats(sample_kline_data)
        last_close = sample_kline_data['close'].iloc[-1]
        
        assert result['current_price'] == pytest.approx(last_close)
    
    def test_empty_data(self):
        empty_df = pd.DataFrame()
        result = compute_price_stats(empty_df)
        
        assert isinstance(result, dict)
        assert result['current_price'] == 0


class TestVolumeStats:
    """Test P0: compute_volume_stats"""
    
    def test_basic_structure(self, sample_kline_data):
        result = compute_volume_stats(sample_kline_data)
        
        assert isinstance(result, dict)
        required_fields = [
            'total_volume', 'avg_volume', 'max_volume', 'min_volume',
            'latest_volume', 'volume_ratio', 'volume_ma5', 'volume_ma10', 'volume_ma20'
        ]
        
        for field in required_fields:
            assert field in result, f"Missing field: {field}"
    
    def test_total_volume(self, sample_kline_data):
        result = compute_volume_stats(sample_kline_data)
        
        assert result['total_volume'] == pytest.approx(sample_kline_data['volume'].sum())
    
    def test_moving_averages(self, sample_kline_data):
        result = compute_volume_stats(sample_kline_data)
        
        # MA values should be positive
        assert result['volume_ma5'] > 0
        assert result['volume_ma10'] > 0
        assert result['volume_ma20'] > 0


class TestChangeStats:
    """Test P0: compute_change_stats"""
    
    def test_basic_structure(self, sample_kline_data):
        result = compute_change_stats(sample_kline_data)
        
        assert isinstance(result, dict)
        required_fields = [
            'avg_change_rate', 'max_change_up', 'max_change_down',
            'up_days', 'down_days', 'flat_days', 'win_rate',
            'limit_up_days', 'limit_down_days'
        ]
        
        for field in required_fields:
            assert field in result, f"Missing field: {field}"
    
    def test_day_counts(self, sample_kline_data):
        result = compute_change_stats(sample_kline_data)
        total_days = len(sample_kline_data)
        
        assert result['up_days'] + result['down_days'] + result['flat_days'] <= total_days
    
    def test_win_rate_range(self, sample_kline_data):
        result = compute_change_stats(sample_kline_data)
        
        assert 0 <= result['win_rate'] <= 100


class TestTurnoverStats:
    """Test P0: compute_turnover_stats"""
    
    def test_basic_structure(self, sample_kline_data):
        result = compute_turnover_stats(sample_kline_data)
        
        assert isinstance(result, dict)
        required_fields = [
            'avg_turnover_rate', 'max_turnover_rate', 'min_turnover_rate',
            'turnover_std', 'high_turnover_days', 'low_turnover_days'
        ]
        
        for field in required_fields:
            assert field in result, f"Missing field: {field}"
    
    def test_turnover_days(self, sample_kline_data):
        result = compute_turnover_stats(sample_kline_data)
        
        assert result['high_turnover_days'] >= 0
        assert result['low_turnover_days'] >= 0


class TestPriceVolumeCorrelation:
    """Test P1: compute_price_volume_correlation"""
    
    def test_basic_structure(self, sample_kline_data):
        result = compute_price_volume_correlation(sample_kline_data)
        
        assert isinstance(result, dict)
        required_fields = [
            'correlation_coefficient', 'correlation_strength',
            'divergence_count', 'spike_15x', 'spike_2x', 'spike_3x', 'spike_5x',
            'price_up_volume_up', 'price_up_volume_down',
            'price_down_volume_up', 'price_down_volume_down',
            'volume_trend'
        ]
        
        for field in required_fields:
            assert field in result, f"Missing field: {field}"
    
    def test_correlation_range(self, sample_kline_data):
        result = compute_price_volume_correlation(sample_kline_data)
        
        assert -1 <= result['correlation_coefficient'] <= 1
    
    def test_spike_counts(self, sample_kline_data):
        result = compute_price_volume_correlation(sample_kline_data)
        
        assert result['spike_15x'] >= result['spike_2x']
        assert result['spike_2x'] >= result['spike_3x']
        assert result['spike_3x'] >= result['spike_5x']


class TestCapitalFlowStats:
    """Test P1: compute_capital_flow_stats"""
    
    def test_basic_structure(self, sample_kline_data, sample_capital_flow_data):
        result = compute_capital_flow_stats(sample_kline_data, sample_capital_flow_data)
        
        assert isinstance(result, dict)
        required_fields = [
            'total_net_inflow', 'super_net_inflow', 'big_net_inflow',
            'mid_net_inflow', 'sml_net_inflow',
            'net_inflow_days', 'net_outflow_days', 'capital_flow_strength'
        ]
        
        for field in required_fields:
            assert field in result, f"Missing field: {field}"
    
    def test_flow_days(self, sample_kline_data, sample_capital_flow_data):
        result = compute_capital_flow_stats(sample_kline_data, sample_capital_flow_data)
        
        assert result['net_inflow_days'] + result['net_outflow_days'] <= len(sample_capital_flow_data)
    
    def test_without_capital_data(self, sample_kline_data):
        result = compute_capital_flow_stats(sample_kline_data, None)
        
        assert isinstance(result, dict)
        assert result['total_net_inflow'] == 0


class TestRiskMetrics:
    """Test P1: compute_risk_metrics"""
    
    def test_basic_structure(self, sample_kline_data):
        result = compute_risk_metrics(sample_kline_data)
        
        assert isinstance(result, dict)
        required_fields = [
            'sharpe_ratio', 'max_drawdown', 'annual_volatility', 'profit_loss_ratio'
        ]
        
        for field in required_fields:
            assert field in result, f"Missing field: {field}"
    
    def test_max_drawdown_range(self, sample_kline_data):
        result = compute_risk_metrics(sample_kline_data)
        
        assert 0 <= result['max_drawdown'] <= 100
    
    def test_volatility_positive(self, sample_kline_data):
        result = compute_risk_metrics(sample_kline_data)
        
        assert result['annual_volatility'] >= 0


class TestBacktestVolumeSpike:
    """Test P2: backtest_volume_spike"""
    
    def test_basic_structure(self, sample_kline_data):
        result = backtest_volume_spike(sample_kline_data)
        
        assert isinstance(result, dict)
        assert 'sample_count' in result
        assert 'backtest_results' in result
        assert isinstance(result['backtest_results'], list)
    
    def test_backtest_results_count(self, sample_kline_data):
        result = backtest_volume_spike(sample_kline_data)
        
        # 5 multipliers x 4 hold periods = 20 combinations
        assert len(result['backtest_results']) == 20
    
    def test_win_rate_range(self, sample_kline_data):
        result = backtest_volume_spike(sample_kline_data)
        
        for bt in result['backtest_results']:
            assert 0 <= bt['win_rate'] <= 100


class TestSupportResistance:
    """Test P2: compute_support_resistance"""
    
    def test_basic_structure(self, sample_kline_data):
        result = compute_support_resistance(sample_kline_data)
        
        assert isinstance(result, dict)
        required_fields = [
            'current_price', 'resistance_levels', 'support_levels',
            'pivot_highs', 'pivot_lows', 'ma20', 'ma60', 'price_range'
        ]
        
        for field in required_fields:
            assert field in result, f"Missing field: {field}"
    
    def test_levels_are_lists(self, sample_kline_data):
        result = compute_support_resistance(sample_kline_data)
        
        assert isinstance(result['support_levels'], list)
        assert isinstance(result['resistance_levels'], list)
    
    def test_moving_averages(self, sample_kline_data):
        result = compute_support_resistance(sample_kline_data)
        
        assert result['ma20'] > 0
        assert result['ma60'] > 0


class TestIntradayLayeredStats:
    """Test P3: compute_intraday_layered_stats"""
    
    def test_basic_structure(self, sample_intraday_data):
        result = compute_intraday_layered_stats(sample_intraday_data)
        
        assert isinstance(result, dict)
        required_fields = ['layer1_daily', 'layer2_yearly', 'layer3_aggregated']
        
        for field in required_fields:
            assert field in result, f"Missing field: {field}"
    
    def test_layer3_aggregated(self, sample_intraday_data):
        result = compute_intraday_layered_stats(sample_intraday_data)
        layer3 = result['layer3_aggregated']
        
        assert 'total_trading_days' in layer3
        assert 'total_bars' in layer3
        assert 'compression_ratio' in layer3
        assert 'intraday_features' in layer3
    
    def test_compression_ratio(self, sample_intraday_data):
        result = compute_intraday_layered_stats(sample_intraday_data)
        
        # Compression ratio should be > 1 (optimization)
        assert result['layer3_aggregated']['compression_ratio'] > 1


class TestComputeAllBasicStats:
    """Test: compute_all_basic_stats (comprehensive entry)"""
    
    def test_complete_structure(self, sample_kline_data, sample_capital_flow_data):
        result = compute_all_basic_stats(sample_kline_data, sample_capital_flow_data)
        
        assert isinstance(result, dict)
        
        # P0 stats
        assert 'price_stats' in result
        assert 'volume_stats' in result
        assert 'change_stats' in result
        assert 'turnover_stats' in result
        
        # P1 stats
        assert 'price_volume_correlation' in result
        assert 'capital_flow_stats' in result
        assert 'risk_metrics' in result
    
    def test_without_capital_flow(self, sample_kline_data):
        result = compute_all_basic_stats(sample_kline_data, None)
        
        assert 'capital_flow_stats' in result


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
