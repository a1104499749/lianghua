---
name: futuapi-copylint
description: 富途 API 拷贝可行性检查。比对后端 infrastructure/market_data/ 与 opend-skills/skills/futuapi/scripts/,从命名/签名/返回类型/依赖图/覆盖率 5 维度产出"是否可以直接 import"的判断。富途 SDK 版本升级后,后端新增功能前,排查"后端是否在重复造 opend 轮子"时自动使用。
allowed-tools: Bash Read
metadata:
  version: 1.0.0
  author: lianghua-team
---

# 富途 API 拷贝可行性检查 (futuapi-copylint)

## 描述

**目的**:机械扫描后端富途适配层 vs opend-skills 演示脚本,识别"后端在重复造 opend 轮子"的位置,提供"参考实现 + 写自己适配器"vs"直接 import" 的明确边界。

**核心断言**：
- 后端是 SDK 库（OOP + DI + 重试 + 限流 + DataFrame 返回），opend 是 AI 演示脚本（函数式 + 直连 + dict list 返回）—— **禁止直接 import opend 脚本到后端**。
- 名字覆盖率 66.7% 不代表可复用 66.7%，必须叠加签名匹配度检查。

## 使用场景

- 用户说"富途脚本拷到后端" / "futuapi copylint" / "futuapi 一致性" / "futuapi 复用"
- 富途 SDK 版本升级后(opend-skills 更新,后端可能漂移)
- 后端新增富途相关功能前(先看 opend 是否有参考实现)
- CI 周期巡检(每 PR 跑一次)
- 自动化:`python .trae/skills/futuapi-copylint/scripts/check.py`

## 指令

### 5 维检查流程

#### A. 命名对齐
- 后端 `FutuClient.get_*` 方法(15 个)
- opend `get_*.py` 脚本(80 个)
- 归一化:`get_cur_kline`/`get_history_kline` → `get_kline`、`get_company_profile_api` → `get_company_profile`、`get_stock_basicinfo` → `get_stock_info`
- 状态:✅ SAFE(签名完全一致)/ ⚠️ DRIFT(签名不同)/ ❌ BLOCK(opend 无)/ 🆕 NEW(opend 有后端无)

#### B. 签名差异
- 对每个匹配的方法,逐参数对比类型注解
- 标注:参数类型不同 / 后端独有 / opend 独有
- 决定能否"参考实现"还是"必须重写"

#### C. 返回类型差异
- 后端统一返回 `pandas DataFrame`(供 repository 转 entity)
- opend 统一返回 `dict list` / `None`(供 CLI 打印)
- 决定适配层(shim)的转换逻辑

#### D. 依赖图差异
- 后端用项目内部模块:`shared.infrastructure.retry.futu_retry` 等(限流/重试/DI)
- opend 用 `common.py` 工具函数(无重试,无 DI)
- 决定"拷过去"会不会丢能力(自动重试/限流)

#### E. 覆盖率统计
- `matched_total / total_backend_methods`
- **关键**:覆盖率 66.7% 不代表可复用 66.7% — 必须叠加签名匹配度检查
- 100% 名字匹配 + 0% 签名匹配 = 实际复用率 0%

## 用法

### 人类可读输出
```bash
python .trae/skills/futuapi-copylint/scripts/check.py
```

### JSON 输出(CI 用)
```bash
python .trae/skills/futuapi-copylint/scripts/check.py --json > copylint.json
```

### 严格模式(任何 warning 都视为失败)
```bash
python .trae/skills/futuapi-copylint/scripts/check.py --strict
```

## 退出码
- `0` = CONSISTENT(可复用)
- `1` = DRIFT(需人工评审)
- `2` = 路径异常

## 当前状态(2026-06-18)
```
A. 命名对齐      [DRIFT]
   ✅ SAFE      0 个
   ⚠️  DRIFT   10 个
   ❌ BLOCK     5 个
   🆕 NEW      68 个
B. 签名差异     10 处
C. 返回类型     后端→DataFrame: 12 个;opend 有注解: 0 个
D. 依赖图       后端内部 import: 3 个;opend 内部 import: 55 个
E. 覆盖率       66.7% (10/15)

结论: 不能直接拷贝 opend-skills 到后端
```

## 5 维差异根因

| 维度 | 后端 | opend | 根因 |
|---|---|---|---|
| 架构 | 类 OOP + DI 单例 | 函数式,每次 new ctx | 后端是 SDK 库,opend 是 AI 演示脚本 |
| 签名 | `get_history_kline(code, start, end, ktype, autype, max_count)` | `get_kline(code, ktype, num, start, end, rehab, max_page, session, output_json)` | 后端面向 repository(opend 面向 CLI) |
| 返回 | pandas DataFrame | dict list | 后端要接 DDD Entity,opend 只需打印 |
| 依赖 | `shared.infrastructure.retry.futu_retry` | 无重试,只有 common.py | 后端是生产代码,opend 是 demo |
| 职责 | DDD Port/Adapter | 直连 SDK | 后端要隔离外部变化,opend 透明 |

## 推荐路径

1. **保留现状** — 后端针对性重构(限流/重试/DI/DF 转换),opend 作为 AI 调试工具
2. **若需深度复用** — 后端改写为 shim 适配器,签名沿用 opend 风格(但保留 DF 返回)
3. **新增功能时** — 必须先跑 copylint 看 opend 是否有参考实现(opend 68 个 NEW 是后端能力地图)

## 与 .trae 已有 skill 的关系

| Skill | 关系 |
|---|---|
| `arch-audit` | 检查 DDD 分层是否符合规范 → copylint 是它针对 futu 适配层的延伸 |
| `consistency-check` | 检查前后端枚举/路径一致性 → copylint 是它针对后端 vs SDK 一致性的延伸 |
| `code-review` | 通用代码审查 → copylint 是"是否在重复造 SDK 轮子"的专门检查 |
| `openapi-sync` | 检查 OpenAPI 同步 → copylint 与之无直接关系 |

## 约束

- **禁止**直接 import opend-skills 脚本到后端代码（架构/返回类型/依赖图差异不可调和）。
- **禁止**只看名字覆盖率就判定"可复用"——必须叠加签名 + 返回类型 + 依赖图三维匹配。
- **必须**在 PR 涉及富途适配层变更时跑 copylint，避免引入新的 DRIFT。
- **不得**手动修改 opend-skills 目录下的脚本（opend 是只读参考实现）。

## 实现细节

- **stdlib only / 零依赖**(参考 `arch-audit/scan.py` 范式)
- **不执行拷贝** — 只产出报告,所有写操作需用户显式确认
- **可重复执行** — 基于 AST 解析,任何时候跑都给出稳定结果
- **415 行** — 简洁可读,新成员 5 分钟看懂全貌
