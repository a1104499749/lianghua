"""
技术因子模块

实现基于价格、成交量等市场数据的技术因子。
所有因子使用 pandas 向量化操作，避免逐行循环。
"""

import numpy as np
import pandas as pd
from typing import Optional

from .base import BaseFactor


# ===== 动量因子 =====

class MomentumFactor(BaseFactor):
    """动量因子

    计算公式: momentum = (close - close_n) / close_n
    其中 close_n 为 N 日前的收盘价。

    经济学含义: 衡量过去 N 个交易日的累计收益率。
    正值表示上涨趋势，负值表示下跌趋势。
    """

    def __init__(self, n: int = 5):
        """初始化动量因子

        Args:
            n: 回看周期（交易日数），默认 5
        """
        self.n = n

    def calculate(self, df: pd.DataFrame) -> pd.Series:
        """计算 N 日动量

        Args:
            df: OHLCV 数据，需包含 'close' 列

        Returns:
            pd.Series: 动量值序列
        """
        close = df['close'].astype(float)
        close_n = close.shift(self.n)
        momentum = (close - close_n) / close_n
        return momentum

    def get_name(self) -> str:
        return f"momentum_{self.n}"

    def get_category(self) -> str:
        return "technical"

    def get_description(self) -> str:
        return f"{self.n}日动量因子 = (当日收盘价 - {self.n}日前收盘价) / {self.n}日前收盘价"


class ReverseFactor(BaseFactor):
    """反转因子

    计算公式: reverse = -momentum
    即 reverse = (close_n - close) / close_n

    经济学含义: 衡量过去 N 个交易日的回调幅度。
    正值表示近期下跌（预期反弹），负值表示近期上涨（预期回调）。
    """

    def __init__(self, n: int = 5):
        """初始化反转因子

        Args:
            n: 回看周期（交易日数），默认 5
        """
        self.n = n

    def calculate(self, df: pd.DataFrame) -> pd.Series:
        """计算 N 日反转因子

        Args:
            df: OHLCV 数据，需包含 'close' 列

        Returns:
            pd.Series: 反转因子值序列
        """
        close = df['close'].astype(float)
        close_n = close.shift(self.n)
        reverse = (close_n - close) / close_n
        return reverse

    def get_name(self) -> str:
        return f"reverse_{self.n}"

    def get_category(self) -> str:
        return "technical"

    def get_description(self) -> str:
        return f"{self.n}日反转因子 = -动量，近期涨幅过大则回调概率高"


# ===== 波动率因子 =====

class VolatilityFactor(BaseFactor):
    """波动率因子

    计算公式: volatility = std(daily_return, n)
    其中 daily_return = close.pct_change()

    经济学含义: 衡量过去 N 个交易日的收益波动性。
    值越大表示价格波动越剧烈，风险越高。
    """

    def __init__(self, n: int = 20):
        """初始化波动率因子

        Args:
            n: 计算周期（交易日数），默认 20
        """
        self.n = n

    def calculate(self, df: pd.DataFrame) -> pd.Series:
        """计算 N 日收益波动率

        Args:
            df: OHLCV 数据，需包含 'close' 列

        Returns:
            pd.Series: 年化波动率序列（日波动率 × sqrt(252)）
        """
        close = df['close'].astype(float)
        daily_return = close.pct_change()
        volatility = daily_return.rolling(window=self.n, min_periods=self.n).std()
        # 年化波动率
        annualized_vol = volatility * np.sqrt(252)
        return annualized_vol

    def get_name(self) -> str:
        return f"volatility_{self.n}"

    def get_category(self) -> str:
        return "technical"

    def get_description(self) -> str:
        return f"{self.n}日收益波动率（年化）= 日收益率标准差 × √252"


class ATRFactor(BaseFactor):
    """ATR标准化因子

    计算公式: ATR因子 = ATR(n) / close

    经济学含义: 用收盘价标准化后的平均真实波幅，消除了价格量纲影响。
    值越大表示相对于价格的波动越大。
    """

    def __init__(self, n: int = 14):
        """初始化ATR因子

        Args:
            n: ATR 计算周期，默认 14
        """
        self.n = n

    def calculate(self, df: pd.DataFrame) -> pd.Series:
        """计算标准化 ATR

        Args:
            df: OHLCV 数据，需包含 'high', 'low', 'close' 列

        Returns:
            pd.Series: ATR / close 序列
        """
        high = df['high'].astype(float)
        low = df['low'].astype(float)
        close = df['close'].astype(float)

        # 计算 True Range
        prev_close = close.shift(1)
        tr1 = high - low
        tr2 = (high - prev_close).abs()
        tr3 = (low - prev_close).abs()
        true_range = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)

        # 计算 ATR (指数移动平均)
        atr = true_range.ewm(span=self.n, adjust=False).mean()

        # 标准化: ATR / close
        atr_normalized = atr / close
        return atr_normalized

    def get_name(self) -> str:
        return f"atr_{self.n}"

    def get_category(self) -> str:
        return "technical"

    def get_description(self) -> str:
        return f"{self.n}日ATR标准化因子 = ATR({self.n}) / 收盘价"


# ===== 换手率因子 =====

class TurnoverFactor(BaseFactor):
    """换手率因子

    计算公式: turnover_rate_ma = mean(turnover_rate, n)

    经济学含义: 衡量过去 N 个交易日的平均换手率。
    值越大表示交易越活跃，可能暗示市场关注度高或流动性好。
    需要 df 中包含 'turnover_rate' 列。
    """

    def __init__(self, n: int = 5):
        """初始化换手率因子

        Args:
            n: 计算周期（交易日数），默认 5
        """
        self.n = n

    def calculate(self, df: pd.DataFrame) -> pd.Series:
        """计算 N 日平均换手率

        Args:
            df: OHLCV 数据，需包含 'turnover_rate' 列

        Returns:
            pd.Series: N 日平均换手率序列

        Raises:
            KeyError: df 中缺少 'turnover_rate' 列时尝试用 volume 替代
        """
        if 'turnover_rate' in df.columns:
            turnover_rate = df['turnover_rate'].astype(float)
        else:
            # 若无换手率列，尝试用成交量的变化率近似
            # 但这不是真正的换手率，仅作回退处理
            volume = df['volume'].astype(float)
            turnover_rate = volume / volume.rolling(window=250, min_periods=20).mean()

        ma_turnover = turnover_rate.rolling(window=self.n, min_periods=self.n).mean()
        return ma_turnover

    def get_name(self) -> str:
        return f"turnover_{self.n}"

    def get_category(self) -> str:
        return "technical"

    def get_description(self) -> str:
        return f"{self.n}日平均换手率"


class VolumeFactor(BaseFactor):
    """量比因子

    计算公式: volume_ratio = volume / mean(volume, n)

    经济学含义: 当日成交量相对于过去 N 日平均成交量的倍数。
    值 > 1 表示放量，< 1 表示缩量。
    """

    def __init__(self, n: int = 5):
        """初始化量比因子

        Args:
            n: 计算周期（交易日数），默认 5
        """
        self.n = n

    def calculate(self, df: pd.DataFrame) -> pd.Series:
        """计算量比

        Args:
            df: OHLCV 数据，需包含 'volume' 列

        Returns:
            pd.Series: 量比序列
        """
        volume = df['volume'].astype(float)
        avg_volume = volume.rolling(window=self.n, min_periods=self.n).mean()
        volume_ratio = volume / avg_volume
        return volume_ratio

    def get_name(self) -> str:
        return f"volume_{self.n}"

    def get_category(self) -> str:
        return "technical"

    def get_description(self) -> str:
        return f"量比 = 当日成交量 / {self.n}日平均成交量"


# ===== 技术指标因子 =====

class RSIFactor(BaseFactor):
    """RSI 因子

    计算公式:
        gain = max(close - prev_close, 0)
        loss = max(prev_close - close, 0)
        avg_gain = ewm(gain, span=n)
        avg_loss = ewm(loss, span=n)
        RS = avg_gain / avg_loss
        RSI = 100 - 100 / (1 + RS)

    经济学含义: 相对强弱指标，衡量价格变动的速度和幅度。
    值域 [0, 100]，> 70 通常认为超买，< 30 通常认为超卖。
    直接使用 RSI 值作为因子。
    """

    def __init__(self, n: int = 14):
        """初始化RSI因子

        Args:
            n: RSI 计算周期，默认 14
        """
        self.n = n

    def calculate(self, df: pd.DataFrame) -> pd.Series:
        """计算 RSI

        Args:
            df: OHLCV 数据，需包含 'close' 列

        Returns:
            pd.Series: RSI 值序列，范围 [0, 100]
        """
        close = df['close'].astype(float)
        delta = close.diff()

        gain = delta.clip(lower=0)
        loss = (-delta).clip(lower=0)

        avg_gain = gain.ewm(span=self.n, adjust=False).mean()
        avg_loss = loss.ewm(span=self.n, adjust=False).mean()

        # 避免除零
        rs = avg_gain / avg_loss.replace(0, np.nan)
        rsi = 100 - 100 / (1 + rs)

        # 当 avg_loss = 0 时 RSI = 100
        rsi = rsi.fillna(100)
        return rsi

    def get_name(self) -> str:
        return f"rsi_{self.n}"

    def get_category(self) -> str:
        return "technical"

    def get_description(self) -> str:
        return f"RSI({self.n}) 相对强弱指标，>70超买，<30超卖"


class MACDFactor(BaseFactor):
    """MACD 因子

    计算公式:
        EMA12 = ewm(close, span=12)
        EMA26 = ewm(close, span=26)
        DIF = EMA12 - EMA26
        DEA = ewm(DIF, span=9)
        MACD柱 = 2 × (DIF - DEA)

    经济学含义: MACD 柱状图值（DIF - DEA 的 2 倍）。
    正值表示多头动量增强，负值表示空头动量增强。
    """

    def __init__(self, fast: int = 12, slow: int = 26, signal: int = 9):
        """初始化MACD因子

        Args:
            fast: 快线 EMA 周期，默认 12
            slow: 慢线 EMA 周期，默认 26
            signal: 信号线 EMA 周期，默认 9
        """
        self.fast = fast
        self.slow = slow
        self.signal = signal

    def calculate(self, df: pd.DataFrame) -> pd.Series:
        """计算 MACD 柱状图

        Args:
            df: OHLCV 数据，需包含 'close' 列

        Returns:
            pd.Series: MACD 柱状图值序列
        """
        close = df['close'].astype(float)

        ema_fast = close.ewm(span=self.fast, adjust=False).mean()
        ema_slow = close.ewm(span=self.slow, adjust=False).mean()

        dif = ema_fast - ema_slow
        dea = dif.ewm(span=self.signal, adjust=False).mean()

        macd_hist = 2 * (dif - dea)
        return macd_hist

    def get_name(self) -> str:
        return "macd"

    def get_category(self) -> str:
        return "technical"

    def get_description(self) -> str:
        return "MACD柱状图 = 2 × (DIF - DEA)，默认参数(12, 26, 9)"


class KDJFactor(BaseFactor):
    """KDJ 因子 (J 值)

    计算公式:
        RSV = (close - lowest_low(n)) / (highest_high(n) - lowest_low(n)) × 100
        K = ewm(RSV, com=2)  (即 SMA(RSV, 3, 1))
        D = ewm(K, com=2)    (即 SMA(K, 3, 1))
        J = 3 × K - 2 × D

    经济学含义: KDJ 的 J 值，对价格变化最为敏感。
    J > 100 通常认为超买，J < 0 通常认为超卖。
    """

    def __init__(self, n: int = 9, m1: int = 3, m2: int = 3):
        """初始化KDJ因子

        Args:
            n: RSV 计算周期，默认 9
            m1: K 线平滑周期，默认 3
            m2: D 线平滑周期，默认 3
        """
        self.n = n
        self.m1 = m1
        self.m2 = m2

    def calculate(self, df: pd.DataFrame) -> pd.Series:
        """计算 KDJ 的 J 值

        Args:
            df: OHLCV 数据，需包含 'high', 'low', 'close' 列

        Returns:
            pd.Series: J 值序列
        """
        high = df['high'].astype(float)
        low = df['low'].astype(float)
        close = df['close'].astype(float)

        lowest_low = low.rolling(window=self.n, min_periods=self.n).min()
        highest_high = high.rolling(window=self.n, min_periods=self.n).max()

        # RSV: 价格在 N 日高低点区间中的位置
        hl_range = highest_high - lowest_low
        rsv = ((close - lowest_low) / hl_range.replace(0, np.nan)) * 100
        rsv = rsv.fillna(50)

        # K、D 平滑 (使用 SMA(3,1) 即 ewm(com=2))
        alpha = 1.0 / self.m1
        k = rsv.ewm(alpha=alpha, adjust=False).mean()
        d = k.ewm(alpha=1.0 / self.m2, adjust=False).mean()

        # J 值
        j = 3 * k - 2 * d
        return j

    def get_name(self) -> str:
        return "kdj"

    def get_category(self) -> str:
        return "technical"

    def get_description(self) -> str:
        return "KDJ的J值 = 3K - 2D，J>100超买，J<0超卖"


class BollingerFactor(BaseFactor):
    """布林带位置因子

    计算公式:
        middle = SMA(close, n)
        std = rolling_std(close, n)
        upper = middle + 2 × std
        lower = middle - 2 × std
        bollinger_pos = (close - lower) / (upper - lower)

    经济学含义: 价格在布林带中的相对位置，值域 [0, 1]。
    接近 1 表示价格靠近上轨（相对高位），接近 0 表示价格靠近下轨（相对低位）。
    超出 [0, 1] 表示突破布林带。
    """

    def __init__(self, n: int = 20, num_std: float = 2.0):
        """初始化布林带位置因子

        Args:
            n: 移动平均周期，默认 20
            num_std: 标准差倍数，默认 2.0
        """
        self.n = n
        self.num_std = num_std

    def calculate(self, df: pd.DataFrame) -> pd.Series:
        """计算布林带位置

        Args:
            df: OHLCV 数据，需包含 'close' 列

        Returns:
            pd.Series: 价格在布林带中的相对位置
        """
        close = df['close'].astype(float)

        middle = close.rolling(window=self.n, min_periods=self.n).mean()
        std = close.rolling(window=self.n, min_periods=self.n).std()

        upper = middle + self.num_std * std
        lower = middle - self.num_std * std

        band_width = upper - lower
        bollinger_pos = (close - lower) / band_width.replace(0, np.nan)

        return bollinger_pos

    def get_name(self) -> str:
        return f"bollinger_{self.n}"

    def get_category(self) -> str:
        return "technical"

    def get_description(self) -> str:
        return f"布林带位置 = (close - lower) / (upper - lower)，周期{self.n}，{self.num_std}倍标准差"
