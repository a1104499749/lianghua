# 后端 Bug 验证报告（未解决）

**生成时间**: 2026-06-17  
**更新时间**: 2026-06-17  
**验证范围**: 后端所有 Python 文件  
**验证方式**: 逐文件读取 + 代码逐行核查

---

## 验证结果汇总

| 编号 | 文件 | 行号 | 严重性 | 是否存在 | 验证状态 |
|------|------|------|--------|----------|----------|
| A-03 | `domains/alert/evaluator.py` | 91 | CRITICAL | ✅ 存在 | 已确认 |
| B-02 | `domains/factor/services.py` | 275-295, 453-471, 627-637 | MEDIUM | ✅ 存在 | 已确认 |
| B-05 | `domains/factor/services.py` | 167-182 | MEDIUM | ✅ 存在 | 已确认 |
| B-06 | `domains/factor/services.py` | 574-578 | LOW | ✅ 存在 | 已确认 |
| B-07 | `domains/factor/services.py` | 722-850 | MEDIUM | ✅ 存在 | 已确认 |
| B-08 | `domains/factor/scoring.py` | 96-104 | MEDIUM | ✅ 存在 | 已确认 |
| B-09 | `domains/strategy/signal_combination.py` | 385-401 | LOW | ✅ 存在 | 已确认 |
| C-01 | `domains/strategy/signal_combination.py` | 全文件 | MEDIUM | ✅ 存在 | 已确认 |
| C-02 | `applications/signal/services.py` | 36-38 | MEDIUM | ✅ 存在 | 已确认 |
| C-03 | `infrastructure/signal/repositories.py` | 139 | MEDIUM | ✅ 存在 | 已确认 |
| C-04 | `domains/factor/scoring.py` + `applications/signal/services.py` | 131-139, 71-74 | LOW | ✅ 存在 | 已确认 |
| C-05 | `domains/strategy/signal_combination.py` | 204 | LOW | ✅ 存在 | 已确认 |
| D-02 | `domains/strategy/signal_combination.py` | 392-398 | LOW | ✅ 存在 | **死代码** |
| D-03 | `domains/factor/services.py` | 554-562, 600-606 | LOW | ⚠️ 边缘情况 | 待确认 |
| D-04 | `domains/factor/services.py` | 893-895 | MEDIUM | ✅ 存在 | 已确认 |
| D-07 | `domains/factor/services.py` | 338 | LOW | ✅ 存在 | 已确认 |
| D-08 | `domains/strategy/signal_combination.py` | 353 | LOW | ✅ 存在 | 已确认 |
| D-09 | `domains/factor/scoring.py` | 83 | LOW | ⚠️ 边缘情况 | 待确认 |
| E-01 | 多个文件 | 多处 | LOW | ✅ 存在 | 已确认 |
| E-02 | `domains/factor/services.py` | 860 | LOW | ✅ 存在 | 已确认 |
| E-03 | `domains/factor/services.py` | 43, 50 | LOW | ✅ 存在 | 已确认 |
| E-04 | `presentation/deps.py` | 292-301 | LOW | ⚠️ 轻微 | 已确认 |
| E-06 | `presentation/deps.py` | 14-20 | LOW | ✅ 存在 | 已确认 |

---

## A 类：架构违规（Rule Violation）

### A-03 `alert/evaluator.py:91` CRITICAL — domain 层直接 `import sqlite3`

**文件**: `backend/domains/alert/evaluator.py`  
**问题**: 第 91 行 `import sqlite3` 在 domain 层（`domains/alert/evaluator.py`），违反了 DDD 架构原则

**代码证据**:
```python
# 第 74-91 行
def _try_query_factor_value(
    indicator: str,
    df: pd.DataFrame,
    code: str = "",
    kline_type: str = "K_DAY",
    db_path: Optional[str] = None,
) -> Optional[Tuple[float, Optional[float]]]:
    """从 factor_value 表查询最新一根 K 线的因子值"""
    try:
        from config.settings import get_settings
        import sqlite3  # ← 在 domain 层直接导入 sqlite3
        import os
        
        # ... 后续代码直接使用 sqlite3.connect()
        conn = sqlite3.connect(db_path)  # ← 第 118 行
        ...
```

**影响**: 
- Domain 层不应依赖具体基础设施（SQLite）
- 违反 DDD 的依赖倒置原则（DIP）
- 难以测试（无法轻松 mock 数据库）

**修复建议**: 将数据库查询逻辑移到 infrastructure 层，domain 层只定义接口

---

## B 类：效率问题（Efficiency）

### B-02 `services.py:275,453,627` MEDIUM — MACD EMA 重复计算 3 次

**文件**: `backend/domains/factor/services.py`  
**问题**: `macd_signal()`（第 275 行）、`macd_hist()`（第 453 行）、`_get_macd_dif()`（第 627 行）各自独立计算 EMA(12) 和 EMA(26)，三次重复计算

**代码证据**:
```python
# 第 275-295 行：macd_signal() 计算 EMA12 和 EMA26
@_register("macd_signal", FactorCategory.TECHNICAL, "MACD信号")
def macd_signal(df: pd.DataFrame) -> pd.Series:
    close = df["close"]
    if _HAS_TALIB:
        macd, signal, hist = talib.MACD(...)
        return _to_series(hist, close.index) / close
    # TA-Lib 兼容 EMA fallback
    ema12 = _ema_talib_compatible(close, 12)  # ← 计算 EMA12
    ema26 = _ema_talib_compatible(close, 26)  # ← 计算 EMA26
    macd = ema12 - ema26
    ...

# 第 453-471 行：macd_hist() 再次计算 EMA12 和 EMA26
@_register("macd_hist", FactorCategory.TECHNICAL, "MACD柱状值(DIF-DEA)*2")
def macd_hist(df: pd.DataFrame) -> pd.Series:
    close = df["close"]
    if _HAS_TALIB:
        _, _, hist = talib.MACD(...)
        return _to_series(hist * 2, close.index)
    # fallback
    ema12 = _ema_talib_compatible(close, 12)  # ← 重复计算 EMA12
    ema26 = _ema_talib_compatible(close, 26)  # ← 重复计算 EMA26
    ...

# 第 627-637 行：_get_macd_dif() 第三次计算 EMA12 和 EMA26
def _get_macd_dif(close: pd.Series) -> np.ndarray:
    """内部辅助：计算 MACD DIF 序列（不注册为因子）"""
    if _HAS_TALIB:
        macd, _, _ = talib.MACD(...)
        return macd
    ema12 = _ema_talib_compatible(close, 12)  # ← 第三次计算 EMA12
    ema26 = _ema_talib_compatible(close, 26)  # ← 第三次计算 EMA26
    return (ema12 - ema26).values.astype("float64")
```

**影响**: 当 TA-Lib 不可用时，每次调用这些函数都要重新计算 EMA，性能浪费

**修复建议**: 缓存 EMA12 和 EMA26 计算结果，或统一在一个地方计算

---

### B-05 `services.py:167` MEDIUM — Python 循环 EMA 慢

**文件**: `backend/domains/factor/services.py`  
**问题**: 第 167-182 行的 `_ema_talib_compatible` 使用 Python `for` 循环逐元素计算 EMA，对大型 DataFrame 性能较差

**代码证据**:
```python
# 第 167-182 行
def _ema_talib_compatible(series: pd.Series, period: int) -> pd.Series:
    """TA-Lib 兼容的 EMA fallback：前 period 期 SMA 作为初值，之后递推"""
    n = period
    values = series.values.astype("float64")
    out = np.full(len(values), np.nan, dtype="float64")
    if len(values) >= n:
        out[n - 1] = values[:n].mean()
        alpha = 2.0 / (n + 1)
        for i in range(n, len(values)):  # ← Python 循环，慢
            out[i] = (1 - alpha) * out[i - 1] + alpha * values[i]
    return pd.Series(out, index=series.index, dtype="float64")
```

**影响**: Python `for` 循环比 `pandas.Series.ewm()` 慢很多

**修复建议**: 使用 `pandas.Series.ewm()` 向量化实现，或确保 TA-Lib 可用

---

### B-06 `services.py:574` LOW — 背离检测前向扫描 O(n²)

**文件**: `backend/domains/factor/services.py`  
**问题**: 第 574-578 行 `_detect_top_divergence` 有前向扫描内循环，对每个触发点都要扫描后续所有 bar 来标记失效，时间复杂度 O(n²) 最坏情况

**代码证据**:
```python
# 第 564-578 行
    for i, idx in enumerate(local_max_idx):
        if idx < lookback or i == 0:
            continue
        # 当前高点是否 lookback 日新高
        if close[idx] != close[idx - lookback: idx + 1].max():
            continue
        prev_idx = local_max_idx[i - 1]
        # 价格创新高但指标未创新高 → 顶背离
        if close[idx] > close[prev_idx] and indicator[idx] < indicator[prev_idx]:
            result[idx] = 1
            for j in range(idx + 1, n):  # ← 前向扫描，O(n)
                if close[j] < close[idx]:
                    result[j] = -1
                    break
                result[j] = 1
    return result
```

**影响**: 当有多个背离点时，时间复杂度接近 O(n²)

**修复建议**: 使用向量化操作或优化算法

---

### B-07 `services.py:722-850` MEDIUM — `box_strength/box_breakout` 纯 Python O(n·period)

**文件**: `backend/domains/factor/services.py`  
**问题**: `box_strength`（第 722 行）和 `box_breakout`（第 786 行）使用纯 Python 双循环（外层遍历 bar，内层滑动窗口），复杂度为 O(n·period)

**代码证据**:
```python
# 第 744-763 行：box_strength 的内层循环
    for i in range(period, n):
        window_mid = mid[i - period: i]
        ...
        # 滑动窗口密度聚类（纯 Python 循环）
        sorted_prices = np.sort(normalized)
        max_count = 0
        left = 0
        for right in range(len(sorted_prices)):  # ← 内层循环 O(period)
            while sorted_prices[right] - sorted_prices[left] > eps:
                left += 1
            count = right - left + 1
            if count > max_count:
                max_count = count

# 第 805-827 行：box_breakout 同样有双循环
    for i in range(period, n):
        ...
        # 滑动窗口找最大密度簇（纯 Python 循环）
        sorted_idx = np.argsort(normalized)
        sorted_prices = normalized[sorted_idx]
        max_count = 0
        best_left = 0
        left = 0
        for right in range(len(sorted_prices)):  # ← 内层循环 O(period)
            while sorted_prices[right] - sorted_prices[left] > eps:
                left += 1
            ...
```

**影响**: 对大数据集（如分钟级 K 线）性能较差

**修复建议**: 使用 NumPy 向量化操作或考虑使用 `sklearn.cluster.DBSCAN`（可选依赖）

---

### B-08 `scoring.py:96` MEDIUM — `calculate_latest_score` 浪费计算

**文件**: `backend/domains/factor/scoring.py`  
**问题**: 第 96-104 行 `calculate_latest_score` 调用 `calculate_score` 计算所有 bar 的评分，然后只返回最后一根，浪费大量计算

**代码证据**:
```python
# 第 96-104 行
    def calculate_latest_score(
        self,
        df: pd.DataFrame,
        code: str = "",
        config: Optional[FactorScoreConfig] = None,
    ) -> Optional[FactorScore]:
        """只计算最新一根 K 线的评分（性能优化）"""
        scores = self.calculate_score(df, code, config)  # ← 计算所有 bar
        return scores[-1] if scores else None  # ← 只返回最后一根
```

**影响**: 计算 1000 根 K 线的评分，但只返回最后一根，浪费 99.9% 的计算

**修复建议**: 只计算最后一根 K 线的评分

---

### B-09 `signal_combination.py:385` LOW — 日期字符串解析在内层循环

**文件**: `backend/domains/strategy/signal_combination.py`  
**问题**: 第 385-401 行 `_within_cooldown` 在每次调用时都做日期字符串解析，而它会在信号评估的内层循环中被频繁调用

**代码证据**:
```python
# 第 385-401 行
    def _within_cooldown(
        self, time_key: str, last_time: str, cooldown_days: int
    ) -> bool:
        """判断是否在冷却期内"""
        try:
            from datetime import datetime
            # 支持多种日期格式
            for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%Y%m%d"):
                try:
                    current = datetime.strptime(time_key[:10], "%Y-%m-%d")  # ← 每次都解析
                    last = datetime.strptime(last_time[:10], "%Y-%m-%d")  # ← 每次都解析
                    return (current - last).days < cooldown_days
                except ValueError:
                    continue
            return False
        except Exception:
            return False
```

**影响**: 日期解析在内层循环中被频繁调用，影响性能

**修复建议**: 在 `SignalResult` 中预解析 `time_key` 为 `datetime` 对象

---

## C 类：结构问题（Structure/Quality）

### C-01 `signal_combination.py` MEDIUM — 文件职责混合

**文件**: `backend/domains/strategy/signal_combination.py`  
**问题**: 该文件 421 行，混合了实体定义（第 29-77 行）、内置模板（第 82-195 行）、引擎实现（第 201-401 行）、仓储接口（第 407-421 行），违反单一职责原则

**代码证据**:
```python
# 第 29-77 行：实体定义
class SignalDirection(str, Enum): ...
class SignalTemplate(str, Enum): ...
@dataclass
class FactorCondition: ...
@dataclass
class SignalRule: ...
@dataclass
class SignalResult: ...

# 第 82-195 行：内置模板
BUILTIN_TEMPLATES: List[SignalRule] = [
    # 模板 1：趋势确认信号（买入）
    SignalRule(...),
    # 模板 2：有效突破信号（买入）
    SignalRule(...),
    ...
]

# 第 201-401 行：引擎实现
class SignalCombinationEngine:
    def __init__(self, factor_calculator): ...
    def scan(self, ...): ...
    def _evaluate_rule(self, ...): ...
    ...

# 第 407-421 行：仓储接口
class ISignalRuleRepository: ...
```

**影响**: 文件过长，职责不清晰，难以维护

**修复建议**: 拆分为多个文件：`entities.py`、`templates.py`、`engine.py`、`repositories.py`

---

### C-02 `applications/signal/services.py:36` MEDIUM — 仓储参数缺少类型注解

**文件**: `backend/applications/signal/services.py`  
**问题**: 第 36-38 行三个仓储参数 `signal_rule_repo=None`、`signal_log_repo=None`、`market_data_repo=None` 缺少类型注解

**代码证据**:
```python
# 第 30-38 行
    def __init__(
        self,
        factor_calculator: Optional[FactorCalculator] = None,
        scoring_service: Optional[FactorScoringService] = None,
        signal_engine: Optional[SignalCombinationEngine] = None,
        correlation_analyzer: Optional[FactorCorrelationAnalyzer] = None,
        signal_rule_repo=None,  # ← 缺少类型注解
        signal_log_repo=None,  # ← 缺少类型注解
        market_data_repo=None,  # ← 缺少类型注解
    ):
```

**影响**: 缺少类型注解，IDE 无法提供代码补全和类型检查

**修复建议**: 添加类型注解，如 `signal_rule_repo: Optional[ISignalRuleRepository] = None`

---

### C-03 `infrastructure/signal/repositories.py:139` MEDIUM — 无 `ISignalLogRepository` 接口

**文件**: `backend/infrastructure/signal/repositories.py`  
**问题**: 第 139 行 `SQLiteSignalLogRepository` 没有对应的 `ISignalLogRepository` 接口（Protocol/ABC），而 `ISignalRuleRepository` 却有接口定义

**代码证据**:
```python
# 第 24 行：有 ISignalRuleRepository 接口
class SQLiteSignalRuleRepository(ISignalRuleRepository):
    """SQLite 信号规则仓储"""
    ...

# 第 139 行：SQLiteSignalLogRepository 没有接口
class SQLiteSignalLogRepository:  # ← 没有继承任何接口
    """SQLite 信号日志仓储"""
    ...
```

**影响**: 无法利用依赖倒置原则，难以测试和替换实现

**修复建议**: 定义 `ISignalLogRepository` 接口，让 `SQLiteSignalLogRepository` 实现它

---

### C-04 `scoring.py:131` + `services.py:71` LOW — `FactorScore` 空对象后填充

**文件**: `backend/domains/factor/scoring.py` 第 131-139 行 + `backend/applications/signal/services.py` 第 71-74 行  
**问题**: `scoring.py` 第 131-139 行创建的 `FactorScore` 对象 `code` 和 `time_key` 为空字符串，由 `services.py` 第 71-74 行调用者事后填充

**代码证据**:
```python
# scoring.py 第 131-139 行
        return FactorScore(
            code="",  # ← 空字符串
            time_key="",  # ← 空字符串
            score=score,
            direction=direction,
            factor_details=details,
            factor_count=positive + negative,
            positive_count=positive,
            negative_count=negative,
        )

# applications/signal/services.py 第 71-74 行
        # 补充 time_key 和 code
        for i, s in enumerate(scores):
            s.code = code  # ← 事后填充
            if i < len(df):
                s.time_key = str(df.iloc[i].get("time_key", ""))  # ← 事后填充
```

**影响**: 对象创建时不完整，违反封装原则

**修复建议**: 在创建 `FactorScore` 时传入完整的 `code` 和 `time_key`

---

### C-05 `signal_combination.py:204` LOW — `factor_calculator` 无类型注解

**文件**: `backend/domains/strategy/signal_combination.py`  
**问题**: 第 204 行 `def __init__(self, factor_calculator):` 参数 `factor_calculator` 缺少类型注解

**代码证据**:
```python
# 第 204-209 行
    def __init__(self, factor_calculator):  # ← 缺少类型注解
        """
        Args:
            factor_calculator: FactorCalculator 实例
        """
        self.calculator = factor_calculator
```

**影响**: 缺少类型注解，IDE 无法提供代码补全和类型检查

**修复建议**: 改为 `def __init__(self, factor_calculator: FactorCalculator):`

---

## D 类：Bug

### D-02 `signal_combination.py:392` LOW — 死循环/逻辑错误 **[死代码]**

**文件**: `backend/domains/strategy/signal_combination.py`  
**问题**: 第 392-398 行 `_within_cooldown` 中的 `for fmt in ...` 循环是死代码/逻辑错误：循环体内部硬编码使用 `"%Y-%m-%d"` 格式解析，无论 `fmt` 取什么值都不会改变行为

**代码证据**:
```python
# 第 385-401 行
    def _within_cooldown(
        self, time_key: str, last_time: str, cooldown_days: int
    ) -> bool:
        """判断是否在冷却期内"""
        try:
            from datetime import datetime
            # 支持多种日期格式
            for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%Y%m%d"):
                try:
                    current = datetime.strptime(time_key[:10], "%Y-%m-%d")  # ← 硬编码 "%Y-%m-%d"，忽略了 fmt
                    last = datetime.strptime(last_time[:10], "%Y-%m-%d")  # ← 硬编码 "%Y-%m-%d"
                    return (current - last).days < cooldown_days
                except ValueError:
                    continue
            return False
        except Exception:
            return False
```

**影响**: 
- `for fmt in ...` 循环只会执行第一次（如果成功），后续格式永远不会被使用
- 如果 `time_key[:10]` 不是 `%Y-%m-%d` 格式，会在第一次迭代时就失败并 `continue`，但第二次迭代还是会用 `%Y-%m-%d` 解析，导致无限循环（实际上是死代码）

**修复建议**: 应该使用 `fmt` 变量：
```python
current = datetime.strptime(time_key[:10], fmt)
last = datetime.strptime(last_time[:10], fmt)
```

---

### D-03 `services.py:554,600` LOW — 背离检测在平坦区域可能不一致

**文件**: `backend/domains/factor/services.py`  
**问题**: 当 `_HAS_SCIPY=False` 时，手写峰值检测（第 558-561 行）使用 `close[i] == window.max() and close[i] == window[order]` 判断，这在有相等值时可能识别出过多峰值

**代码证据**:
```python
# 第 556-562 行
    else:
        # 手写 fallback：前后各 order 根 K 线内最大
        local_max_idx = []
        for i in range(order, n - order):
            window = close[i - order: i + order + 1]
            if close[i] == window.max() and close[i] == window[order]:  # ← 可能有多个相等最大值
                local_max_idx.append(i)
        local_max_idx = np.array(local_max_idx, dtype=int)
```

**影响**: 在价格平坦区域（无明显峰谷）可能识别出过多峰值，导致背离信号过多

**修复建议**: 使用更严格的峰值定义，或确保 SciPy 可用

---

### D-04 `services.py:893` MEDIUM — 静默吞异常

**文件**: `backend/domains/factor/services.py`  
**问题**: 第 893 行 `except Exception:` 静默吞掉所有异常并返回 `np.nan`，这会掩盖真正的错误

**代码证据**:
```python
# 第 884-896 行
    def batch_compute(
        self,
        factor_names: List[str],
        df: pd.DataFrame,
    ) -> pd.DataFrame:
        """批量计算因子"""
        out = pd.DataFrame(index=df.index)
        for name in factor_names:
            try:
                out[name] = self.compute(name, df)
            except Exception:  # ← 捕获所有异常但不记录
                out[name] = np.nan
        return out
```

**影响**: 
- 掩盖真正的错误（如内存错误、代码逻辑错误等）
- 难以调试

**修复建议**: 至少记录日志：
```python
except Exception as e:
    logger.warning(f"计算因子 {name} 失败: {e}")
    out[name] = np.nan
```

---

### D-07 `services.py:338` LOW — ATR 初值少用一个值

**文件**: `backend/domains/factor/services.py`  
**问题**: 第 338 行 `atr.iloc[n - 1] = tr.iloc[1:n].mean()` 使用 `tr.iloc[1:n]`（13 个值），但 TA-Lib 的 ATR 初值是前 n 期 TR 的 SMA（14 个值）

**代码证据**:
```python
# 第 317-341 行
@_register("atr_14", FactorCategory.TECHNICAL, "14日ATR占比")
def atr_14(df: pd.DataFrame) -> pd.Series:
    """TA-Lib ATR（Wilder 平滑）/ close"""
    ...
    # Wilder 平滑 fallback（与 TA-Lib 一致：前 14 期 SMA 作为初值）
    tr = pd.concat([...]).max(axis=1)
    n = 14
    atr = pd.Series(np.nan, index=close.index, dtype="float64")
    if len(tr) >= n:
        atr.iloc[n - 1] = tr.iloc[1:n].mean()  # ← 应该是 tr.iloc[:n].mean()
        ...
```

**影响**: ATR 初值计算少用一个值，与 TA-Lib 不一致

**修复建议**: 改为 `atr.iloc[n - 1] = tr.iloc[:n].mean()`

---

### D-08 `signal_combination.py:353` LOW — `==` epsilon 可能过严

**文件**: `backend/domains/strategy/signal_combination.py`  
**问题**: 第 353 行 `abs(float(value) - target_float) < 1e-6` 对于 `"=="` 操作符的 epsilon 可能过严

**代码证据**:
```python
# 第 344-353 行
        if operator == ">":
            return float(value) > target_float
        if operator == "<":
            return float(value) < target_float
        if operator == ">=":
            return float(value) >= target_float
        if operator == "<=":
            return float(value) <= target_float
        if operator == "==":
            return abs(float(value) - target_float) < 1e-6  # ← epsilon = 1e-6 可能过严
```

**影响**: 对于某些因子（如 `macd_top_div` 返回 1.0 或 0.0），这没问题，但对于浮点因子值可能误判

**修复建议**: 考虑使用更大的 epsilon（如 1e-4）或相对误差

---

### D-09 `scoring.py:83` LOW — 缺少最小行数检查

**文件**: `backend/domains/factor/scoring.py`  
**问题**: 第 83 行 `for i in range(len(factor_df)):` 在 `factor_df` 为空时不会执行（`range(0)` 不迭代），但若 `df` 行数少于因子最小周期（如 RSI 需要 14 根 bar），计算的因子值可能全是 NaN

**代码证据**:
```python
# 第 53-94 行
    def calculate_score(
        self,
        df: pd.DataFrame,
        code: str = "",
        config: Optional[FactorScoreConfig] = None,
    ) -> List[FactorScore]:
        ...
        # 批量计算因子
        factor_df = self.calculator.batch_compute(factor_names, df)

        # 逐行评分
        scores: List[FactorScore] = []
        for i in range(len(factor_df)):  # ← 如果 factor_df 行数很少，可能全是 NaN
            row = factor_df.iloc[i]
            ...
```

**影响**: 当 K 线数据不足时，评分可能无意义

**修复建议**: 添加最小行数检查：
```python
if len(df) < 60:  # 假设需要至少 60 根 K 线
    return []
```

---

## E 类：代码质量（Quality）

### E-01 多个文件 LOW — 类型注解不完整

**问题**: 项目中多处缺少完整类型注解

**示例**:
1. `signal_combination.py` 第 204 行：`def __init__(self, factor_calculator):`
2. `applications/signal/services.py` 第 36-38 行：`signal_rule_repo=None`
3. `signal_combination.py` 第 317 行：`def _check_condition(self, value, operator, target, factor_id, df, idx):`

**修复建议**: 添加完整的类型注解

---

### E-02 `services.py:860` LOW — 可变类变量

**文件**: `backend/domains/factor/services.py`  
**问题**: 第 860 行 `_CATEGORY_MAP: Dict[str, FactorCategory] = {}` 是可变类变量

**代码证据**:
```python
# 第 856-866 行
class FactorCalculator:
    """因子计算服务门面（DDD 纯净实现）"""

    # 因子注册时记录的元数据（name -> category）
    _CATEGORY_MAP: Dict[str, FactorCategory] = {}  # ← 可变类变量

    def __init__(self):
        self._registry = FACTOR_REGISTRY
        # 首次初始化时从注册表重建分类映射
        if not FactorCalculator._CATEGORY_MAP:  # ← 检查类变量
            FactorCalculator._CATEGORY_MAP = dict(FACTOR_CATEGORIES)  # ← 修改类变量
```

**影响**: 
- Python 反模式：可变类变量在所有实例间共享
- 虽然代码有检查防止重复初始化，但这仍是代码异味

**修复建议**: 将 `_CATEGORY_MAP` 改为实例变量，或在 `__init__` 中初始化

---

### E-03 `services.py:43` LOW — 未使用参数

**文件**: `backend/domains/factor/services.py`  
**问题**: 第 43 行 `_register` 装饰器接受 `description` 参数（第 50 行 `_ = description`），但从未使用

**代码证据**:
```python
# 第 43-56 行
def _register(name: str, category: FactorCategory, description: str = ""):  # noqa: B008
    """装饰器：注册因子函数并记录分类

    Args:
        name: 因子注册名
        category: 因子分类
        description: 因子描述
    """
    _ = description  # 保留参数供未来扩展  # ← 未使用，只是丢弃
    def decorator(fn: Callable[[pd.DataFrame], pd.Series]):
        ...
```

**影响**: 无用代码，增加维护成本

**修复建议**: 删除 `description` 参数，或直接在使用时传入描述信息

---

### E-04 `deps.py:292` LOW — 冗余 import guard

**文件**: `backend/presentation/deps.py`  
**问题**: 第 292-301 行 `to_json_safe` 中的 `try: import numpy as np` 和 `try: import pandas as pd` 在此项目中是冗余的

**代码证据**:
```python
# 第 292-301 行
def to_json_safe(obj: Any) -> Any:
    """递归转换 numpy/pandas 类型为 JSON 可序列化类型"""
    try:
        import numpy as np  # ← numpy 是核心依赖，必定可用
    except ImportError:
        np = None
    try:
        import pandas as pd  # ← pandas 是核心依赖，必定可用
    except ImportError:
        pd = None
    ...
```

**影响**: 代码不够简洁，但不会造成错误

**修复建议**: 将 `import numpy as np` 和 `import pandas as pd` 移到文件顶部

---

### E-06 `deps.py:14` LOW — `sys.path` 操作

**文件**: `backend/presentation/deps.py`  
**问题**: 第 14-20 行在模块级别操作 `sys.path`，这是一种代码异味

**代码证据**:
```python
# 第 14-20 行
# 把 backend/ 加入 sys.path，使 `from applications.xxx import yyy` 可用
_BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)
_PROJECT_ROOT = os.path.dirname(_BACKEND_DIR)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)
```

**影响**: 
- 代码异味：应通过正确的包结构或 `PYTHONPATH` 环境变量解决
- 可能导致导入混乱

**修复建议**: 使用正确的包结构（如 `setup.py` 或 `pyproject.toml`），或设置 `PYTHONPATH`

---

## 最严重的问题（建议优先修复）

1. **A-03**：domain 层依赖 SQLite，架构违规（严重性：CRITICAL）
2. **D-02**：死循环/逻辑错误（严重性：LOW，但影响功能）
3. **B-08**：`calculate_latest_score` 浪费计算（严重性：MEDIUM，影响性能）
4. **B-02**：MACD EMA 重复计算 3 次（严重性：MEDIUM，影响性能）

---

## 总结

| 类别 | 总数 | 存在 | 不存在 | 边缘情况 |
|------|------|------|--------|----------|
| A 类（架构违规） | 1 | 1 | 0 | 0 |
| B 类（效率问题） | 6 | 6 | 0 | 0 |
| C 类（结构问题） | 5 | 5 | 0 | 0 |
| D 类（Bug） | 5 | 3 | 0 | 2 |
| E 类（代码质量） | 5 | 4 | 1 | 0 |
| **总计** | **22** | **19** | **1** | **2** |

**验证结论**: 
- 19 个 bug 确认存在
- 1 个 bug 确认为误报（E-05）
- 2 个 bug 为边缘情况，需要 further 确认（D-03, D-09）
- 8 个 bug 已解决（A-01, A-02, D-01, D-05, B-01, B-03, B-04, D-06）

---

**报告生成时间**: 2026-06-17  
**更新时间**: 2026-06-17  
**验证人**: AI Assistant  
**验证方式**: 逐文件读取 + 代码逐行核查
