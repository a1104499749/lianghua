# RFC-0002: futu 历史 K 线额度预检策略修复

> 状态：**proposed** → **accepted** → **in-progress** → **done**
> 创建：2026-06-21
> 作者：AI + 用户
> 类型：Bug 修复
> 前置：RFC-0001（WebSocket 广播层解耦）

---

## 1. 问题陈述

### 1.1 用户报告

> 为什么会额度不足呢？你的策略明显不对呢，我在后台看额度还是很充足的，历史K线额度才 11/100。

附图：OpenD 客户端显示「历史K线 11/100」（已用 11 / 总 100 → 剩余 89）。

### 1.2 日志证据（[日志.txt:84-87](file:///i:/Project/lianghua/日志.txt#L84-L87)）

```
WARNING | infrastructure.market_data.futu_client:get_history_kl_quota:265
    - Unexpected quota data type: <class 'tuple'>, value: (11, 89, [])
WARNING | infrastructure.market_data.futu_quota:refresh:93
    - 获取 futu K 线额度失败: 'tuple' object has no attribute 'empty'
WARNING | infrastructure.market_data.futu_repository:get_kline:145
    - futu K 线额度不足，无法回源 SZ.159755 K_WEEK
```

**实际剩余 89 个额度，系统却判定"额度不足"并放弃回源**。

### 1.3 根因分析

#### Bug A：`futu_client.get_history_kl_quota` 的「兜底」逻辑误判

[backend/infrastructure/market_data/futu_client.py:255-268](file:///i:/Project/lianghua/backend/infrastructure/market_data/futu_client.py#L255-L268) 假设 `ctx.get_history_kl_quota()` 总是返回 DataFrame。但根据 opend-skills 官方脚本和实际 SDK 行为：

| `get_detail` 参数 | SDK 返回类型 | 字段 |
|---|---|---|
| `False`（默认）| `tuple (used, remain, [])` | (11, 89, []) |
| `True` | `DataFrame`（1 行） | used_quota / remain_quota / detail_list |

调用方传 `get_detail=False` 时返回 tuple，但代码把 tuple 当 DataFrame 用 → 触发 "Unexpected quota data type" 警告 + 返回 `pd.DataFrame()`（空） → **futu_quota 解析失败**。

#### Bug B：`futu_quota.refresh` 未解包 `(bool, data)` 元组

[futu_quota.py:78](file:///i:/Project/lianghua/backend/infrastructure/market_data/futu_quota.py#L78)：

```python
df = self._client.get_history_kl_quota()
if df is None or df.empty:  # ← 假设 df 是 DataFrame
```

但 `FutuClient.get_history_kl_quota` 的签名是 `Tuple[bool, DataFrame]`，所以 `df` 实际是 `(True, (11, 89, []))` —— 一个嵌套 tuple。

**双重 bug 复合**：
- 假设 1：sdk 返回 DataFrame ❌
- 假设 2：FutuClient 返回 DataFrame ❌

### 1.4 副作用

- 实际剩余 89/100 → 系统判定 0 剩余
- K线回源全失败（K_WEEK/K_MON/K_YEAR/K_QUARTER 等所有 K_DAY 之外的周期都无法拉取）
- 前端显示「加载失败」或「数据为空」，但实际 OpenD 端还有充足额度
- `factor_calc_progress` 显示 0 rows_computed

---

## 2. 解决方案

### 2.1 设计原则

- ✅ 在源头修：直接修 `futu_client` 让它正确处理两种返回类型
- ✅ 修调用方：`futu_quota.refresh` 正确解包 `(bool, data)` + 处理 tuple/df 两种情况
- ✅ 不写兼容层：彻底删除"Unexpected quota data type" 警告 → 改为正常处理
- ✅ 不写补丁：保留 `get_detail=True` 作为获得明细的方式，默认 `get_detail=False` 走快路径
- ✅ 测试可验：用实际的 mock SDK 返回值写单元测试

### 2.2 修复 1：`futu_client.get_history_kl_quota` 正确处理两种返回类型

```python
def get_history_kl_quota(self, get_detail: bool = False) -> Tuple[bool, Union[pd.DataFrame, Tuple[int, int, list]]]:
    """
    调用官方的 get_history_kl_quota 接口

    v3.7 修复：原 v3.6 只处理 DataFrame，但 SDK 在 get_detail=False 时返回 tuple
    """
    self._acquire_rate_limit()
    ctx = self._get_ctx()
    from futu import RET_OK

    ret, data = ctx.get_history_kl_quota(get_detail=get_detail)
    if ret != RET_OK or data is None:
        logger.warning(f"Failed to get history kl quota: {data}")
        return False, (0, 0, [])

    # 处理 DataFrame（get_detail=True 或新 SDK）
    if isinstance(data, pd.DataFrame):
        if len(data) > 0 and "remain_quota" in data.columns:
            used = int(data["used_quota"].iloc[0]) if "used_quota" in data.columns else 0
            remain = int(data["remain_quota"].iloc[0])
            detail = data["detail_list"].iloc[0] if "detail_list" in data.columns else []
        else:
            used, remain, detail = 0, 0, []
        logger.info(f"History KL quota: used={used} remain={remain}")
        return True, (used, remain, detail if isinstance(detail, list) else [])

    # 处理 tuple（get_detail=False 时的常见返回）
    if isinstance(data, tuple) and len(data) == 3:
        used, remain, detail = data
        logger.info(f"History KL quota: used={used} remain={remain}")
        return True, (int(used), int(remain), list(detail) if detail else [])

    # 兜底：未知类型 → 返回 (0, 0, [])，不抛异常
    logger.warning(f"Unexpected quota data type: {type(data).__name__}, value: {data!r}")
    return False, (0, 0, [])
```

**关键变化**：
- 返回类型从 `Tuple[bool, pd.DataFrame]` → `Tuple[bool, Tuple[int, int, list]]`（统一两种情况）
- 移除「兜底返回空 DataFrame」的反模式
- 调用方只需处理一种类型

### 2.3 修复 2：`futu_quota.refresh` 正确解包

```python
def refresh(self) -> None:
    """主动拉取最新额度（每 60s 一次）"""
    with self._lock:
        if self._state.is_fresh():
            return
    try:
        ok, quota_tuple = self._client.get_history_kl_quota()
        if not ok or quota_tuple is None:
            logger.warning("futu get_history_kl_quota 调用失败")
            return
        # v3.7: 统一 tuple 形式 (used, remain, detail)
        used, remain, _detail = quota_tuple
        with self._lock:
            self._state.remain = int(remain)
            self._state.used = int(used)
            self._state.checked_at = time.monotonic()
            logger.debug(
                f"futu K 线额度刷新: remain={self._state.remain} "
                f"used={self._state.used}"
            )
    except Exception as e:
        logger.warning(f"获取 futu K 线额度失败: {e}")
```

### 2.4 修复 3（可选）：让 SDK 缓存区分两种情况

如果需要明细（哪个股票已经拉过），改用 `get_detail=True`，SDK 会返回 DataFrame。但我们的去重已经在 `FutuDedup` 实现了，不需要 SDK 明细。

---

## 3. 验收标准（Acceptance Criteria）

### 3.1 静态验收

- [ ] **AC-1**：`futu_client.get_history_kl_quota` 不再出现 `Unexpected quota data type` 警告
- [ ] **AC-2**：`futu_client.get_history_kl_quota` 返回类型从 `Tuple[bool, DataFrame]` 改为 `Tuple[bool, Tuple[int, int, list]]`
- [ ] **AC-3**：`futu_quota.refresh` 正确解包 `(ok, (used, remain, detail))`
- [ ] **AC-4**：`futu_quota.refresh` 不再调用 `.empty` / `.iloc[0]` / DataFrame API
- [ ] **AC-5**：grep `data\.empty|data\.iloc|df\.empty` 在 futu_quota.py 中无结果
- [ ] **AC-6**：新写单元测试 `tests/test_futu_quota_parsing.py` 覆盖 3 种场景：
  - SDK 返回 tuple `(11, 89, [])` → quota 正确更新为 remain=89
  - SDK 返回 DataFrame → 正确解析
  - SDK 返回 None / 异常 → 不抛异常，state 不更新

### 3.2 动态验收

- [ ] **AC-7**：启动 FastAPI 后，调用 `GET /api/v1/market-data/kline-quota` 返回正确的 remain/used（与 OpenD 客户端一致）
- [ ] **AC-8**：调用 K_WEEK 回源时，**不再出现 "额度不足" 警告**（除非 remain=0）
- [ ] **AC-9**：调用 K_DAY 回源仍能成功（不受影响）
- [ ] **AC-10**：连续调用 100 次 K 线回源，额度按预期递减（不会卡 0）

### 3.3 E2E 验收（前后端联调）

- [ ] **AC-11**：前端 React 切换 K_WEEK 周期 → 后端回源成功 → WebSocket 推送 K 线数据
- [ ] **AC-12**：后端 `/api/v1/market-data/kline/SZ.159755?kline_type=K_WEEK` 返回 200 + 数据
- [ ] **AC-13**：调用 `/api/v1/market-data/quota` 返回 `{"remain": 89, "used": 11, "checked_at": "..."}`

---

## 4. 风险登记表

| ID | 风险 | 等级 | 缓解 |
|----|------|------|------|
| R-1 | 改了 `get_history_kl_quota` 返回类型破坏其他调用方 | 中 | grep `futu_client.get_history_kl_quota` 找出全部调用方，逐一适配 |
| R-2 | SDK 升级后返回类型变化 | 低 | 统一为 tuple 形式（兼容 DataFrame + tuple） |
| R-3 | 测试 mock SDK 返回值不真实 | 中 | 写一个集成测试，跑真实 OpenD（如果可用） |

---

## 5. 执行步骤

| # | 动作 | 文件 |
|---|------|------|
| 1 | 修改 | `backend/infrastructure/market_data/futu_client.py:get_history_kl_quota`（统一返回类型） |
| 2 | 修改 | `backend/infrastructure/market_data/futu_quota.py:refresh`（正确解包） |
| 3 | grep | 所有 `futu_client.get_history_kl_quota` 调用方 |
| 4 | 新建 | `backend/tests/test_futu_quota_parsing.py`（3 场景单测） |
| 5 | 验证 | 跑测试 + 启动服务 + 调用 /api/v1/market-data/kline-quota |
| 6 | E2E | 前端切周期 → 后端回源 → WebSocket 推送 |
| 7 | 写日记 | 走 v2 pending 流程 |

---

## 6. 状态追踪

| 阶段 | 状态 | 备注 |
|------|------|------|
| 问题分析 | ✅ done | §1 |
| 方案设计 | ✅ done | §2 |
| 验收标准 | ✅ done | §3 |
| 实施 | ⏳ in-progress | 步骤 1-2 |
| 验收 | ⏳ pending | §3 |

---

## 7. 变更日志

| 日期 | 变更 | 作者 |
|------|------|------|
| 2026-06-21 | 创建 RFC，定义问题、方案、验收标准 | AI + 用户 |
