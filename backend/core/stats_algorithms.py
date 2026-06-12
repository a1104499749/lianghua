"""
统计算法库
纯函数实现，无副作用，可复用
包含：P0基础统计、P1进阶统计、P2回测统计
"""
import pandas as pd
import numpy as np
import json
from typing import Dict, List, Any, Optional


# ============================================
# P0 基础统计函数
# ============================================

def compute_price_stats(df: pd.DataFrame) -> Dict[str, Any]:
    """
    价格统计
    输入：K线DataFrame，需包含close列
    """
    if len(df) == 0:
        return {}
    
    close_prices = df['close'].values
    
    return {
        'current_price': float(close_prices[-1]),
        'avg_price': float(np.mean(close_prices)),
        'max_price': float(np.max(close_prices)),
        'min_price': float(np.min(close_prices)),
        'price_std': float(np.std(close_prices)),
        'price_median': float(np.median(close_prices)),
        'price_range': float(np.max(close_prices) - np.min(close_prices)),
        'range_return': float((close_prices[-1] - close_prices[0]) / close_prices[0] * 100),
        'price_skew': float(pd.Series(close_prices).skew()),
        'price_kurtosis': float(pd.Series(close_prices).kurtosis())
    }


def compute_volume_stats(df: pd.DataFrame) -> Dict[str, Any]:
    """
    成交量统计
    输入：K线DataFrame，需包含volume列
    """
    if len(df) == 0:
        return {}
    
    volumes = df['volume'].values
    avg_volume = np.mean(volumes)
    
    # 计算成交量均线
    volume_series = pd.Series(volumes)
    ma5 = volume_series.rolling(5).mean().iloc[-1] if len(volumes) >= 5 else avg_volume
    ma10 = volume_series.rolling(10).mean().iloc[-1] if len(volumes) >= 10 else avg_volume
    ma20 = volume_series.rolling(20).mean().iloc[-1] if len(volumes) >= 20 else avg_volume
    
    # 量比（最新成交量 / 平均成交量）
    volume_ratio = volumes[-1] / avg_volume if avg_volume > 0 else 0
    
    return {
        'total_volume': int(np.sum(volumes)),
        'avg_volume': float(avg_volume),
        'max_volume': int(np.max(volumes)),
        'min_volume': int(np.min(volumes)),
        'latest_volume': int(volumes[-1]),
        'volume_ratio': float(volume_ratio),
        'volume_ma5': float(ma5),
        'volume_ma10': float(ma10),
        'volume_ma20': float(ma20)
    }


def compute_change_stats(df: pd.DataFrame) -> Dict[str, Any]:
    """
    涨跌统计
    输入：K线DataFrame，需包含change_rate列或close列
    """
    if len(df) == 0:
        return {}
    
    # 使用change_rate列，如果没有则用close计算
    if 'change_rate' in df.columns:
        changes = df['change_rate'].values
    else:
        changes = df['close'].pct_change().dropna().values * 100
    
    # 统计涨跌天数
    up_days = int(np.sum(changes > 0))
    down_days = int(np.sum(changes < 0))
    flat_days = int(np.sum(changes == 0))
    total_days = len(changes)
    
    # 涨停跌停统计（A股标准）
    limit_up_days = int(np.sum(changes >= 9.5))
    limit_down_days = int(np.sum(changes <= -9.5))
    
    return {
        'avg_change_rate': float(np.mean(changes)),
        'max_change_up': float(np.max(changes)),
        'max_change_down': float(np.min(changes)),
        'up_days': up_days,
        'down_days': down_days,
        'flat_days': flat_days,
        'win_rate': float(up_days / total_days * 100) if total_days > 0 else 0,
        'limit_up_days': limit_up_days,
        'limit_down_days': limit_down_days
    }


def compute_turnover_stats(df: pd.DataFrame) -> Dict[str, Any]:
    """
    换手率统计
    输入：K线DataFrame，需包含turnover_rate列
    """
    if len(df) == 0 or 'turnover_rate' not in df.columns:
        return {}
    
    turnovers = df['turnover_rate'].values
    avg_turnover = np.mean(turnovers)
    std_turnover = np.std(turnovers)
    
    # 高换手/低换手天数
    high_turnover_days = int(np.sum(turnovers > avg_turnover + std_turnover))
    low_turnover_days = int(np.sum(turnovers < avg_turnover - std_turnover))
    
    return {
        'avg_turnover_rate': float(avg_turnover),
        'max_turnover_rate': float(np.max(turnovers)),
        'min_turnover_rate': float(np.min(turnovers)),
        'turnover_std': float(std_turnover),
        'high_turnover_days': high_turnover_days,
        'low_turnover_days': low_turnover_days
    }


# ============================================
# P1 进阶统计函数
# ============================================

def compute_price_volume_correlation(df: pd.DataFrame) -> Dict[str, Any]:
    """
    量价关系统计
    输入：K线DataFrame，需包含close和volume列
    """
    if len(df) < 10:
        return {}
    
    # 价格涨跌幅
    price_changes = df['close'].pct_change().dropna().values
    # 成交量变化率
    volume_changes = df['volume'].pct_change().dropna().values
    
    # 确保长度一致
    min_len = min(len(price_changes), len(volume_changes))
    price_changes = price_changes[-min_len:]
    volume_changes = volume_changes[-min_len:]
    
    # 相关系数
    corr = np.corrcoef(price_changes, volume_changes)[0, 1] if min_len >= 2 else 0
    
    # 相关强度判断
    if corr >= 0.7:
        corr_strength = '强正相关'
    elif corr >= 0.3:
        corr_strength = '弱正相关'
    elif corr >= -0.3:
        corr_strength = '无相关'
    elif corr >= -0.7:
        corr_strength = '弱负相关'
    else:
        corr_strength = '强负相关'
    
    # 成交量均线
    volumes = df['volume'].values
    volume_ma20 = pd.Series(volumes).rolling(20).mean()
    avg_volume = np.mean(volumes)
    
    # 放量次数统计
    spike_15x = int(np.sum(volumes > 1.5 * avg_volume))
    spike_2x = int(np.sum(volumes > 2 * avg_volume))
    spike_3x = int(np.sum(volumes > 3 * avg_volume))
    spike_5x = int(np.sum(volumes > 5 * avg_volume))
    
    # 量价背离（价格创新高但成交量萎缩）
    divergence_count = 0
    for i in range(1, len(df)):
        price_new_high = df['close'].iloc[i] > df['close'].iloc[:i].max()
        volume_shrink = df['volume'].iloc[i] < volume_ma20.iloc[i] if i >= 20 else False
        if price_new_high and volume_shrink:
            divergence_count += 1
    
    # 价涨量增/缩、价跌量增/缩统计
    price_up_volume_up = 0
    price_up_volume_down = 0
    price_down_volume_up = 0
    price_down_volume_down = 0
    
    for i in range(1, len(df)):
        price_up = df['close'].iloc[i] > df['close'].iloc[i-1]
        volume_up = df['volume'].iloc[i] > df['volume'].iloc[i-1]
        
        if price_up and volume_up:
            price_up_volume_up += 1
        elif price_up and not volume_up:
            price_up_volume_down += 1
        elif not price_up and volume_up:
            price_down_volume_up += 1
        else:
            price_down_volume_down += 1
    
    # 量能趋势（成交量20日均线斜率）
    volume_trend = '震荡'
    if len(volume_ma20.dropna()) >= 10:
        ma20_values = volume_ma20.dropna().values[-10:]
        slope = (ma20_values[-1] - ma20_values[0]) / ma20_values[0]
        if slope > 0.1:
            volume_trend = '上升'
        elif slope < -0.1:
            volume_trend = '下降'
    
    return {
        'correlation_coefficient': float(corr),
        'correlation_strength': corr_strength,
        'divergence_count': divergence_count,
        'spike_15x': spike_15x,
        'spike_2x': spike_2x,
        'spike_3x': spike_3x,
        'spike_5x': spike_5x,
        'price_up_volume_up': price_up_volume_up,
        'price_up_volume_down': price_up_volume_down,
        'price_down_volume_up': price_down_volume_up,
        'price_down_volume_down': price_down_volume_down,
        'volume_trend': volume_trend
    }


def compute_capital_flow_stats(capital_flow_df: pd.DataFrame) -> Dict[str, Any]:
    """
    资金流统计
    输入：资金流DataFrame
    """
    if len(capital_flow_df) == 0:
        return {}
    
    total_days = len(capital_flow_df)
    
    # 累计净流入
    total_in_flow = float(capital_flow_df['in_flow'].sum())
    main_in_flow = float(capital_flow_df['main_in_flow'].sum())
    super_in_flow = float(capital_flow_df['super_in_flow'].sum())
    big_in_flow = float(capital_flow_df['big_in_flow'].sum())
    mid_in_flow = float(capital_flow_df['mid_in_flow'].sum())
    sml_in_flow = float(capital_flow_df['sml_in_flow'].sum())
    
    # 净流入天数
    in_flow_days = int((capital_flow_df['in_flow'] > 0).sum())
    main_in_flow_days = int((capital_flow_df['main_in_flow'] > 0).sum())
    
    return {
        'total_in_flow': total_in_flow,
        'main_in_flow': main_in_flow,
        'super_in_flow': super_in_flow,
        'big_in_flow': big_in_flow,
        'mid_in_flow': mid_in_flow,
        'sml_in_flow': sml_in_flow,
        'in_flow_days': in_flow_days,
        'main_in_flow_days': main_in_flow_days,
        'capital_strength': float(in_flow_days / total_days * 100) if total_days > 0 else 0,
        'main_capital_strength': float(main_in_flow_days / total_days * 100) if total_days > 0 else 0
    }


def compute_risk_metrics(df: pd.DataFrame) -> Dict[str, Any]:
    """
    风险指标统计
    输入：K线DataFrame，需包含close列
    """
    if len(df) < 20:
        return {}
    
    # 日收益率
    daily_returns = df['close'].pct_change().dropna().values
    
    if len(daily_returns) == 0:
        return {}
    
    # 夏普比率（无风险收益按年化2%计算，日化约0.008%）
    risk_free_daily = 0.02 / 252
    excess_returns = daily_returns - risk_free_daily
    sharpe_ratio = np.sqrt(252) * np.mean(excess_returns) / np.std(excess_returns) if np.std(excess_returns) > 0 else 0
    
    # 最大回撤
    close_prices = df['close'].values
    peak = close_prices[0]
    max_drawdown = 0
    
    for price in close_prices:
        if price > peak:
            peak = price
        drawdown = (peak - price) / peak
        if drawdown > max_drawdown:
            max_drawdown = drawdown
    
    # 年化波动率
    annual_volatility = np.std(daily_returns) * np.sqrt(252) * 100
    
    # 盈亏比
    positive_returns = daily_returns[daily_returns > 0]
    negative_returns = daily_returns[daily_returns < 0]
    
    avg_profit = np.mean(positive_returns) if len(positive_returns) > 0 else 0
    avg_loss = abs(np.mean(negative_returns)) if len(negative_returns) > 0 else 1
    profit_loss_ratio = avg_profit / avg_loss if avg_loss > 0 else 0
    
    return {
        'sharpe_ratio': float(sharpe_ratio),
        'max_drawdown': float(max_drawdown * 100),
        'annual_volatility': float(annual_volatility),
        'profit_loss_ratio': float(profit_loss_ratio)
    }


# ============================================
# P2 回测统计函数
# ============================================

def backtest_volume_spike(df: pd.DataFrame, multipliers: List[float] = None, periods: List[int] = None) -> List[Dict[str, Any]]:
    """
    放量回测
    统计放量后N个周期的涨跌概率
    """
    if multipliers is None:
        multipliers = [1.5, 2, 3, 4, 5]
    if periods is None:
        periods = [5, 10, 30, 60]
    
    if len(df) < max(periods) + 20:
        return []
    
    results = []
    volumes = df['volume'].values
    close_prices = df['close'].values
    
    # 计算成交量20日均线
    volume_ma20 = pd.Series(volumes).rolling(20).mean().values
    
    for multiplier in multipliers:
        for hold_period in periods:
            # 识别放量信号
            spike_indices = []
            for i in range(20, len(df) - hold_period):
                if volumes[i] > multiplier * volume_ma20[i]:
                    spike_indices.append(i)
            
            if len(spike_indices) == 0:
                continue
            
            # 计算每个信号点的持有收益
            returns = []
            for idx in spike_indices:
                future_return = (close_prices[idx + hold_period] - close_prices[idx]) / close_prices[idx] * 100
                returns.append(future_return)
            
            returns = np.array(returns)
            win_count = np.sum(returns > 0)
            
            results.append({
                'multiplier': multiplier,
                'hold_period': hold_period,
                'sample_count': len(returns),
                'win_rate': float(win_count / len(returns) * 100),
                'avg_return': float(np.mean(returns)),
                'max_return': float(np.max(returns)),
                'min_return': float(np.min(returns)),
                'profit_loss_ratio': float(abs(np.mean(returns[returns > 0]) / np.mean(returns[returns < 0]))) if np.sum(returns < 0) > 0 else 0
            })
    
    return results


# ============================================
# 综合统计入口函数
# ============================================

def compute_all_basic_stats(df: pd.DataFrame, capital_flow_df: Optional[pd.DataFrame] = None) -> Dict[str, Any]:
    """
    计算所有基础统计（P0 + P1）
    """
    result = {}
    
    # P0 基础统计
    result['price'] = compute_price_stats(df)
    result['volume'] = compute_volume_stats(df)
    result['change'] = compute_change_stats(df)
    result['turnover'] = compute_turnover_stats(df)
    
    # P1 进阶统计
    result['price_volume'] = compute_price_volume_correlation(df)
    result['risk'] = compute_risk_metrics(df)
    
    # 资金流统计（如果有数据）
    if capital_flow_df is not None and len(capital_flow_df) > 0:
        result['capital_flow'] = compute_capital_flow_stats(capital_flow_df)
    
    return result
