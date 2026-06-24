---
name: data-lineage-check
description: 扫描数据血缘追踪与版本管理合规性。验证血缘追踪器实现、8 类 Provider 血缘记录、asset_id 格式、版本管理接入、线程安全。Invoke when 用户说"检查血缘"/"lineage check"/"数据追溯" 或新增 Provider 后或血缘追踪器改动后。
---

# 数据血缘校验 (data-lineage-check)

**目的**：验证数据血缘追踪与版本管理实现完整，**确保每条数据可溯源、可影响分析、可版本回滚**，避免数据黑盒。

## 何时触发

- 用户说"检查血缘" / "lineage check" / "数据追溯" / "血缘校验"
- 新增 Provider 后（需记录血缘）
- 血缘追踪器或版本管理器改动后（`backend/data_infrastructure/lineage/` / `versioning/`）
- 准备合并到 main 之前
- DataLineageDialog 前端组件改动后

## 7 项检查项（来源：`docs/架构/后端架构.md` §数据基础设施层 + `11-data-infrastructure.md`）

| # | 检查项 | 检测方式 | 期望 |
|---|--------|---------|------|
| 1 | **血缘追踪器接口完整** | 检查 `lineage/tracker.py` | 实现 record_lineage / get_lineage / get_downstream_impact / compare_versions |
| 2 | **8 类 Provider 记录血缘** | `grep "record_lineage\|lineage_tracker" dag/providers/*.py` | 8 类 Provider 在 load_asset 后调用 record_lineage |
| 3 | **asset_id 格式一致** | 检查 Provider 中 asset_id 构造 | `{type}:{symbol}:{period}[:{extra}]` 格式 |
| 4 | **版本管理器接入** | 检查 `versioning/manager.py` + Provider 调用 | 实现 record_version / rollback / cleanup_old_versions |
| 5 | **线程安全** | `grep "threading.Lock\|with self._lock" lineage/tracker.py` | 血缘记录/查询有锁保护 |
| 6 | **上游依赖声明正确** | 检查 `_DEPENDENCY_RULES` | 8 类 Provider 依赖关系与文档一致 |
| 7 | **版本对比功能** | 检查 `compare_versions` 实现 | 支持两版差异对比（compute_engine/duration/quality/upstream） |

## 执行方式

### 手工触发

```bash
# 全量扫描（纯 stdlib，零依赖，< 2s）
python .trae/skills/data-lineage-check/scripts/scan.py
```

### 输出格式

```text
[data-lineage-check] 2026-06-24 18:00
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
✅ 1. 血缘追踪器接口完整      (record_lineage/get_lineage/get_downstream_impact/compare_versions)
✅ 2. 8 类 Provider 记录血缘   (8/8: kline/factor/signal/...)
✅ 3. asset_id 格式一致       ({type}:{symbol}:{period}[:{extra}])
✅ 4. 版本管理器接入          (record_version/rollback/cleanup_old_versions)
✅ 5. 线程安全               (threading.Lock 已实现)
❌ 6. 上游依赖声明正确        (6/8: signal/portfolio 依赖缺失)
       缺失: signal_provider 未声明 FACTOR 依赖
       修复: 在 _DEPENDENCY_RULES 中声明 signal depends_on FACTOR
✅ 7. 版本对比功能            (compute_engine/duration/quality/upstream)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
PASS: 6/7  FAIL: 1/7
```

退出码：**0 = 全 PASS**，**1 = 有 FAIL**（CI 可直接 gate）。

## 血缘记录字段说明

```python
@dataclass
class LineageRecord:
    lineage_id: str                    # 唯一 ID（uuid4）
    asset_id: str                      # 数据资产 ID
    version: int                       # 版本号
    source_type: SourceType            # raw_data / computed / manual
    upstream_assets: list[tuple]       # 上游资产 [(asset_id, version)]
    processing_steps: list[ProcessingStep]  # 处理步骤
    compute_engine: Optional[str]      # talib / pandas / fallback
    computed_at: datetime              # 计算时间
    compute_duration_ms: float         # 计算耗时
    quality_score: float               # 质量评分
    quality_issues: list[str]          # 质量问题
```

## 8 类 Provider 依赖关系（文档基线）

| Provider | 上游依赖 | asset_id 格式 |
|----------|---------|--------------|
| KLineProvider | 无（原始数据） | `kline:{code}:{kt}` |
| FactorProvider | KLINE | `factor:{code}:{kt}:{name}` |
| SignalProvider | FACTOR + KLINE | `signal:{code}:{kt}:score\|scan\|{rule_id}` |
| PortfolioProvider | 无（append-only） | `position:{pid}\|status\|orders\|trades\|{code}` |
| RiskProvider | POSITION + KLINE + FACTOR | `risk:{pid}:metrics\|concentration\|drawdown` |
| AlertProvider | SIGNAL + REALTIME_QUOTE | `alert:{code}\|all:rules\|logs\|stats` |
| BacktestProvider | KLINE + FACTOR | `backtest:{code}:{kt}:{strategy}\|multi` |
| RealtimeProvider | 无（原始数据流） | `realtime_quote:{code}` |

## 三大查询场景

1. **溯源查询**：`get_lineage(asset_id)` — 数据从哪来
2. **影响分析**：`get_downstream_impact(asset_id)` — 数据变了影响什么
3. **版本对比**：`compare_versions(asset_id, v_a, v_b)` — 两版差异

## 不做什么

- ❌ 不检查业务逻辑正确性（因子算法由 `factor-validation` 负责）
- ❌ 不修改血缘代码（只扫描报告）
- ❌ 不检查前端 DataLineageDialog（由 `skeleton-lint` 间接覆盖）
- ❌ 不替代 code review

## 关联

- 上游依赖：`docs/架构/后端架构.md` §数据基础设施层 + `.trae/rules/11-data-infrastructure.md`
- 配套 skill：`data-quality-check`（质量校验） / `arch-audit`（架构约束） / `factor-validation`（因子校准）
- 源码：`backend/data_infrastructure/lineage/` + `backend/data_infrastructure/versioning/`
- 前端：`frontend/src/shared/components/data-health/DataLineageDialog.tsx`

## 进化

检查项可调整，但**改 7 项必须同步改 `docs/架构/后端架构.md` §数据基础设施层**。任何对检查项的变更触发"规则进化"meta-rule（见 `.trae/rules/09-rule-evolution.md`）。
