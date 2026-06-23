---
name: data-quality-check
description: 扫描数据基础设施层的数据质量实现，验证 8 条质量硬约束（每类数据有 validator / 6 层质量校验完整 / 质量事件通过 EventBus 发布 / 缓存键格式规范 / 质量评分 0-100 / 修复建议非空 / 实时数据格式校验 / 回测结果完整性）。扫描结果含违规位置、影响范围、修复建议。
---

# 数据质量检查 (data-quality-check)

**目的**：每次数据基础设施层代码变更后自动验证 8 条数据质量硬约束。**脏数据不出门**，避免下游计算被污染。

## 何时触发

- 用户说"数据质量检查"/"质量扫描"/"质量校验"
- 数据基础设施层代码变更后（validator / quality / cache 相关）
- Phase 1 / 2 / 3 各阶段完成后
- 准备发布前的质量门禁

## 8 条质量约束

| # | 约束 | 检测方式 |
|---|---|---|
| 1 | **每个数据类型有对应 validator** | `grep -rE "class.*Validator|def.*validate" backend/domains/` 需覆盖 K线/因子/信号/持仓/风控/预警/回测/实时行情 8 类 |
| 2 | **质量校验 6 层完整** | 检查是否包含：完整性(completeness) / 格式(format) / 逻辑(logic) / 时序(timeline) / 异常值(outlier) / 质量评分(score) |
| 3 | **质量事件通过 EventBus 发布** | `grep -rE "QUALITY_ISSUE|ASSET_ERROR|QualityIssueEvent|AssetErrorEvent" backend/` 必须命中 EventBus publish 调用 |
| 4 | **缓存键格式正确** | 缓存键需符合 `{asset_type}:{symbol}:{period}:{version}` 格式，不能混用分隔符 |
| 5 | **质量评分 0-100 分，低于 60 分禁止下游计算** | validator 中需有 score 字段，且下游计算入口有 `score >= 60` 守卫 |
| 6 | **质量问题有修复建议（非空 fix 字段）** | 质量事件 / 异常对象中必须包含 `fix` 或 `suggestion` 字段 |
| 7 | **实时数据有格式校验** | 实时行情推送路径中需有非空 / 正数 / 时间格式三类校验 |
| 8 | **回测结果有完整性校验** | 回测引擎输出需校验：净值曲线连续 / 交易记录完整 / 无 NaN |

## 执行方式

### 手工触发

```bash
# 全量扫描（纯 stdlib，零依赖，< 2s）
python .trae/skills/data-quality-check/scripts/scan.py
```

### 输出格式

```text
[data-quality-check] 2026-06-23 10:00
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
✅ 1. 8 类数据 validator 覆盖       (8/8 覆盖)
✅ 2. 6 层质量校验完整              (6/6 层存在)
❌ 3. 质量事件 EventBus 发布        (0 hits)
       FIX: 在 validator 中通过 EventBus.publish(QualityIssueEvent) 发布
✅ 4. 缓存键格式规范                (符合 asset_type:symbol:period:version)
...
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
PASS: 6/8  FAIL: 2/8
```

退出码：**0 = 全 PASS**，**1 = 有 FAIL**（CI 可直接 gate）。

### 命令行参数

- `--root <path>`：指定项目根目录（默认当前目录）
- `--json`：输出 JSON 格式（便于 CI 解析）

## 不做什么

- ❌ 不修改任何数据（只读扫描）
- ❌ 不跑业务逻辑 / 不执行回测
- ❌ 不替代单元测试（只是静态结构检查）
- ❌ 不验证数值正确性（只验证校验机制是否存在）

## 关联

- 上游依赖：`docs/重构方案/数据基础设施层总体设计方案-v3.0.md`（质量体系源头）
- 配套 skill：`arch-audit`（架构硬约束） / `ci-trigger`（跑测试+构建）
- 相关规则：`.trae/rules/11-data-infrastructure.md`
