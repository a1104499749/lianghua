---
name: data-lineage-check
description: 扫描数据基础设施层的血缘追踪和版本管理实现，验证 7 条血缘硬约束（计算类 Provider 记录血缘 / 血缘 5 字段完整 / 版本号正确递增 / SQLite 表有 version 列 / DAG 失效传播 / 血缘查询 API / 版本回滚）。扫描结果含违规位置、影响范围、修复建议。
---

# 数据血缘检查 (data-lineage-check)

**目的**：每次数据基础设施层代码变更后自动验证 7 条血缘与版本硬约束。**数据可溯源、版本可回滚**，避免计算结果不可复现。

## 何时触发

- 用户说"血缘检查"/"版本检查"/"血缘扫描"
- 数据基础设施层代码变更后（lineage / versioning / provider 相关）
- Phase 2 / 3 完成后
- 杀手级功能开发前（确保血缘体系已就位）

## 7 条血缘与版本约束

| # | 约束 | 检测方式 |
|---|---|---|
| 1 | **所有计算类 Provider 记录血缘** | 因子 / 信号 / 回测结果的 Provider 中需有 lineage 记录调用 |
| 2 | **血缘记录包含 5 字段** | 上游资产(upstream) / 处理步骤(steps) / 计算引擎(engine) / 耗时(duration) / 质量评分(quality_score) |
| 3 | **版本号正确递增** | 新版本 > 旧版本，查询默认取 MAX(version)，版本号单调递增 |
| 4 | **SQLite 表有 version 列** | kline_cache / factor_results / signal_results 等核心表必须有 version 字段 |
| 5 | **DAG 失效传播配置正确** | 上游更新 → 下游标记 STALE，依赖关系图中失效可传播 |
| 6 | **血缘查询 API 可用** | 提供溯源(upstream) / 影响分析(downstream) / 版本对比(diff) 三类查询 |
| 7 | **版本回滚功能可用** | 支持指定 version 查询旧版数据，回滚不影响新版数据 |

## 执行方式

### 手工触发

```bash
# 全量扫描（纯 stdlib，零依赖，< 2s）
python .trae/skills/data-lineage-check/scripts/scan.py
```

### 输出格式

```text
[data-lineage-check] 2026-06-23 10:00
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
✅ 1. 计算类 Provider 血缘记录       (3/3 类 Provider 覆盖)
❌ 2. 血缘 5 字段完整                (3/5 字段)
       缺失: duration, quality_score
       FIX: 在 LineageRecord 中补充 duration 和 quality_score 字段
✅ 3. 版本号递增逻辑                  (version > prev_version 存在)
...
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
PASS: 5/7  FAIL: 2/7
```

退出码：**0 = 全 PASS**，**1 = 有 FAIL**（CI 可直接 gate）。

### 命令行参数

- `--root <path>`：指定项目根目录（默认当前目录）
- `--json`：输出 JSON 格式（便于 CI 解析）

## 不做什么

- ❌ 不修改任何数据（只读扫描）
- ❌ 不跑业务逻辑 / 不执行回测 / 不触发计算
- ❌ 不验证血缘数据的准确性（只验证机制是否存在）
- ❌ 不替代数据迁移测试

## 关联

- 上游依赖：`docs/重构方案/数据基础设施层总体设计方案-v3.0.md` §4（血缘与版本体系）
- 配套 skill：`data-quality-check`（质量体系） / `arch-audit`（架构硬约束）
- 相关规则：`.trae/rules/11-data-infrastructure.md`
