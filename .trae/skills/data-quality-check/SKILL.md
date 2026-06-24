---
name: data-quality-check
description: 扫描数据基础设施层质量引擎合规性。验证 8 类校验器注册完整性、六层校验覆盖、评分公式一致性、Provider 接入、异常隔离。Invoke when 用户说"检查数据质量"/"质量校验"/"quality check" 或新增 Provider/校验器后或质量引擎改动后。
---

# 数据质量校验 (data-quality-check)

**目的**：验证数据基础设施层质量引擎实现与文档一致，**确保 8 类数据全部经过质量校验**，避免脏数据污染下游计算。

## 何时触发

- 用户说"检查数据质量" / "质量校验" / "quality check" / "validate quality"
- 新增 Provider 或校验器后
- 质量引擎改动后（`backend/data_infrastructure/quality/`）
- 准备合并到 main 之前
- Phase 3b 质量引擎完善任务完成后

## 8 项检查项（来源：`docs/架构/后端架构.md` §数据基础设施层 + `11-data-infrastructure.md`）

| # | 检查项 | 检测方式 | 期望 |
|---|--------|---------|------|
| 1 | **8 类校验器文件存在** | `ls backend/data_infrastructure/quality/validators/` | kline/factor/signal/portfolio/risk/alert/backtest/realtime 8 个 validator 文件 |
| 2 | **校验器已注册到引擎** | `grep "register_validator" backend/data_infrastructure/container.py` | 8 类 asset_type 全部注册 |
| 3 | **六层校验完整** | 检查每个 validator 是否实现：完整性/格式/逻辑/时序/异常值/评分 | K 线必须有 5 层（完整性/格式/逻辑/时序/异常值），其他类型按需 |
| 4 | **评分公式一致** | `grep "100.0 - error_count" backend/data_infrastructure/quality/engine.py` | `score = max(0.0, 100.0 - error_count * 20.0 - warning_count * 5.0)` |
| 5 | **Provider 调用质量校验** | `grep "quality_engine.validate\|validate(" backend/data_infrastructure/dag/providers/*.py` | 8 类 Provider 在 load_asset 后调用 validate |
| 6 | **异常隔离** | 检查 engine.py 校验器执行有 try/except | 单个校验器失败不影响其他校验器 |
| 7 | **质量事件记录** | `grep "_quality_events\|get_quality_events" engine.py` | 质量事件存入 deque（最近 200 条） |
| 8 | **评分阈值可查询** | `grep "get_quality_score\|get_quality_coverage" engine.py` | 支持按 asset_id 查询评分 + 覆盖率统计 |

## 执行方式

### 手工触发

```bash
# 全量扫描（纯 stdlib，零依赖，< 2s）
python .trae/skills/data-quality-check/scripts/scan.py
```

### 输出格式

```text
[data-quality-check] 2026-06-24 18:00
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
✅ 1. 8 类校验器文件存在          (8/8: kline/factor/signal/portfolio/risk/alert/backtest/realtime)
✅ 2. 校验器已注册到引擎          (8/8 registered)
✅ 3. 六层校验完整               (kline: 5层, factor: 5层, ...)
✅ 4. 评分公式一致               (100 - error*20 - warning*5)
❌ 5. Provider 调用质量校验       (6/8: signal/portfolio 未调用)
       缺失: signal_provider.py / portfolio_provider.py
       修复: 在 load_asset() 完成后调用 quality_engine.validate()
✅ 6. 异常隔离                   (try/except 已实现)
✅ 7. 质量事件记录               (deque maxlen=200)
✅ 8. 评分阈值可查询             (get_quality_score + get_quality_coverage)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
PASS: 7/8  FAIL: 1/8
```

退出码：**0 = 全 PASS**，**1 = 有 FAIL**（CI 可直接 gate）。

## 评分公式说明

```
score = max(0.0, 100.0 - error_count * 20.0 - warning_count * 5.0)
```

- ERROR 级别问题：每个扣 20 分
- WARNING 级别问题：每个扣 5 分
- 最低 0 分，最高 100 分
- `passed = (error_count == 0)`

## 8 类数据校验器职责

| 类型 | 校验重点 | asset_id 格式 |
|------|---------|--------------|
| kline | OHLC 关系、时序升序、3-sigma 异常 | `kline:{code}:{kt}` |
| factor | NaN 比例、Inf 值、平稳性 | `factor:{code}:{kt}:{name}` |
| signal | 信号密度、信号冲突 | `signal:{code}:{kt}:...` |
| portfolio | 持仓非负、资金充足 | `position:{pid}\|...` |
| risk | 指标范围、止损止盈合理 | `risk:{pid}:...` |
| alert | 规则完整、通知可达 | `alert:{code}\|...` |
| backtest | 收益合理、无未来函数 | `backtest:{code}:{kt}:...` |
| realtime | 报价非负、时间新鲜 | `realtime_quote:{code}` |

## 不做什么

- ❌ 不跑业务测试（pytest 由 `ci-trigger` 负责）
- ❌ 不修改校验器代码（只扫描报告）
- ❌ 不检查业务规则正确性（因子算法由 `factor-validation` 负责）
- ❌ 不替代 code review

## 关联

- 上游依赖：`docs/架构/后端架构.md` §数据基础设施层 + `.trae/rules/11-data-infrastructure.md`
- 配套 skill：`data-lineage-check`（血缘校验） / `factor-validation`（因子校准） / `arch-audit`（架构约束）
- 源码：`backend/data_infrastructure/quality/`

## 进化

检查项可调整，但**改 8 项必须同步改 `docs/架构/后端架构.md` §数据基础设施层**。任何对检查项的变更触发"规则进化"meta-rule（见 `.trae/rules/09-rule-evolution.md`）。
