## .trae 规则与技能覆盖度评估 + 重构大纲

> 基于 `.trae/rules/`（7 文件）+ `.trae/skills/`（3 目录）+ 官方文档 + 日志.txt 分析
> 评估日期：2026-06-18

---

### 一、现有规则覆盖度评估

#### 1.1 当前 7 个规则文件

| 文件 | frontmatter | 覆盖范围 | 问题 |
|------|------------|---------|------|
| `00-project-overview.md` | `alwaysApply: true` | 项目总览/contexts/约束 | 含大量 v1→v2 迁移历史 |
| `01-backend-python.md` | `globs: backend/**/*.py` | 后端开发规范 | 数字频繁过时(因子数/router数) |
| `02-frontend-react.md` | `globs: frontend/src/**/*.{ts,tsx}` | 前端开发规范 | 最完整但 433 行过长 |
| `03-api-design.md` | `description` only | API 契约规范 | **缺 globs，不会自动触发**；错误码表过时 |
| `04-git-commit.md` | `scene: git_message` | Git 提交规范 | 正常 |
| `06-testing.md` | `globs: backend/tests/**/*.py` | 测试规范 | 目录布局与实际不符(test_xxx/子目录不存在) |
| `07-rule-evolution.md` | 复杂 globs | 规则进化 meta-rule | 引用"6 个 rule"实际 7 个 |

#### 1.2 当前 3 个技能

| 技能 | 用途 | 状态 |
|------|------|------|
| `arch-audit` | 架构合规性扫描 | 在用 |
| `ci-trigger` | CI 触发配置 | 在用 |
| `openapi-sync` | OpenAPI spec 同步 | 在用（但 openapi-spec.json 文件缺失） |

#### 1.3 覆盖缺口

| 领域 | 现状 | 严重度 |
|------|------|--------|
| **日志规范** | 无规则 | P0 — 量化系统需严格审计日志 |
| **安全规范** | 无规则（仅 api_utils 有 SQL 注入检查） | P0 — 输入验证/依赖安全 |
| **性能规范** | 散落在 01-backend 中（TA-Lib 优先） | P1 — 需独立成规则 |
| **代码审查** | 无规则 | P1 — 审查清单和流程 |
| **WebSocket 规范** | 无规则 | P1 — 三通道广播无规范约束 |
| **前端状态管理** | 散落在 02-frontend §6 | P2 — 可合并到主规则 |
| **错误码契约** | 03-api-design §2 表过时 | P0 — 表只列 12 码，实际 35 码 |
| **DuckDB/SQLite 双库规范** | 无规则 | P1 — OLTP/OLAP 边界无约束 |
| **因子系统规范** | 01-backend §11 仅 10 行 | P1 — 49 个因子缺分类/命名/注册规范 |
| **BFF 聚合层规范** | 无规则 | P2 — kline markers BFF 无约束 |

---

### 二、现有规则的历史包袱分析

当前规则文件包含大量**不应出现在规范中的历史信息**：

| 包袱类型 | 出现次数 | 示例 |
|---------|---------|------|
| v1/v2 迁移标记 | 15+ | "v1 缺，v2 新增"、"v1 塞进 strategy，v2 独立" |
| 已废警告 | 12+ | "Flask 已废"、"set_xxx_deps 已废"、"core/ 已废" |
| 数字漂移 | 8+ | "7 个 contexts"(实际8)、"30 个因子"(实际49)、"7 个 router"(实际10) |
| 硬编码数字 | 20+ | "49 个因子"、"11 个 app service" — 每加一个功能就要改 |
| v1 路径引用 | 6+ | "backend/web/api/"、"core/data_cache.py" |
| 重复约束 | 10+ | "严禁事项"在 00/01/02/03 四处重复 |

**核心问题**：规则文件混杂了"是什么"（规范）和"从哪来"（迁移记录），导致数字过时、历史包袱干扰 AI 理解。

---

### 三、重构大纲：无历史包袱的规则体系

#### 3.1 设计原则

1. **只写"是什么"**：不写 v1/v2 迁移史、不写"已废"标记
2. **不硬编码数字**：用 `ls` 命令替代"49 个因子"这类数字
3. **单一职责**：每个规则文件只管一个领域
4. **frontmatter 一致**：统一用 `globs` 触发，`alwaysApply` 仅用于总览
5. **严禁事项集中**：所有"严禁"统一在总览中声明，子规则不重复

#### 3.2 目录结构

```
.trae/rules/
├── 00-project-overview.md          # alwaysApply: true — 项目总览 + 全局约束
├── 01-backend.md                   # globs: backend/**/*.py — 后端开发规范
├── 02-frontend.md                  # globs: frontend/src/**/*.{ts,tsx} — 前端开发规范
├── 03-api-contract.md              # globs: backend/presentation/**/*.py, frontend/src/**/services/*Api.ts
├── 04-git-workflow.md              # scene: git_message — Git 工作流
├── 05-testing.md                   # globs: backend/tests/**/*.py, frontend/src/**/*.test.{ts,tsx}
├── 06-logging.md                   # globs: backend/**/*.py — 日志规范（新增）
├── 07-security.md                  # alwaysApply: true — 安全规范（新增）
├── 08-performance.md               # globs: backend/domains/**/*.py — 性能规范（新增）
└── 09-rule-evolution.md            # description 触发 — 规则进化 meta-rule
```

**变化说明**：
- 删除编号跳跃（06→05，07→09）
- 03 从 `api-design` 改为 `api-contract`，增加 globs 覆盖前后端 API 文件
- 新增 06-logging、07-security、08-performance
- 04 从 `git-commit` 扩展为 `git-workflow`（含分支策略）

#### 3.3 各文件大纲

---

**00-project-overview.md**（alwaysApply: true）

```
# lianghua 项目总览

## 项目定位
- 一句话定位
- 技术栈矩阵（语言/框架/数据库/前端）
- 模块化单体（不做微服务）

## 后端领域
- ls backend/domains/ 的领域列表（命令，不硬编码）
- 每个领域一句话职责

## 应用服务层
- ls backend/applications/ 的服务列表
- 三准则（何时用 application service）

## 前端领域
- ls frontend/src/domains/ 的领域列表
- 与后端映射关系

## 全局硬约束（唯一声明处）
1. API 路径 /api/v1/*
2. Depends() 注入
3. 业务逻辑落 domains/
4. 跨领域用 application service
5. 前端业务落 domains/

## 全局严禁清单（唯一声明处）
- 汇总所有"严禁"，子规则不再重复

## 速查命令
- grep 检测命令列表
```

---

**01-backend.md**（globs: backend/**/*.py）

```
# 后端 Python/FastAPI 开发规范

## 目录布局
- 当前结构树（命令生成，不手写）

## 依赖注入
- Depends + Protocol 范式
- 代码示例

## Application Service 三准则
- 跨领域 / 事务边界 / 5+步编排

## API 路径
- /api/v1/* 前缀
- 路由注册方式

## Pydantic v2
- 新语法要求

## 异步边界
- 同步库 + asyncio.to_thread
- 何时 async / 何时 sync

## 长耗时任务
- 后台线程 + WebSocket 推送

## 错误响应
- api_success / api_error 用法
- 错误码引用 → 03-api-contract.md

## 回测引擎
- T+1/T+0 成交模式
- BacktestEngine 使用方式

## 严禁清单
- 引用 00 全局清单 + 后端特有约束
```

---

**02-frontend.md**（globs: frontend/src/**/*.{ts,tsx}）

```
# 前端 React/TypeScript 开发规范

## 技术栈版本锁定
- 包版本表（从 package.json 提取）

## V3 SmartWorkspace 架构
- 三栏布局
- URL 驱动 currentDomain
- Container / Engine 分层

## 目录布局
- 当前结构树

## 组件规范
- shadcn/ui + cva
- 颜色 token（Tailwind 主题）
- 玻璃态 / 光晕

## 状态管理三层拆分
- React Query（服务端）/ Zustand（客户端）/ useGlobalStore（导航）

## K 线渲染
- Lightweight Charts v5 API
- react-resizable-panels v4 API

## orval + customInstance
- 代码生成流程

## 跨领域调用
- 正确模式 + 反模式

## 命名规范
- 文件/Hook/组件/类型命名约定

## 严禁清单
- 引用 00 + 前端特有
```

---

**03-api-contract.md**（globs: backend/presentation/**/*.py, frontend/src/**/services/*Api.ts）

```
# API 契约规范

## 统一响应格式
- {code, data, message}

## 错误码完整清单
- 从后端 api_utils.py 自动生成的完整错误码表
- 修改错误码必须同步的 4 处文件

## 路由前缀
- /api/v1/* 全局前缀

## 8 大功能 → 领域 → 入口 service 映射表

## 前后端契约同步流程
- 后端改 schema → export_openapi → orval → tsc

## AdjustType 等枚举的统一约定
- 复权：NONE/QFQ/HFQ
- K线类型：K_DAY/K_WEEK/...
- ReportType：小写字符串

## 严禁清单
- 引用 00 + API 特有
```

---

**05-testing.md**（globs: backend/tests/**/*.py, frontend/src/**/*.test.*）

```
# 测试开发规范

## 测试栈
- 后端 pytest + httpx
- 前端 vitest + jsdom

## 目录布局
- 当前测试文件结构

## 协议 fake + Depends override（后端核心范式）
- 代码示例

## 覆盖率要求
- domains/services.py: 100%
- applications/: 跨领域编排验证
- presentation/: httpx + Depends override
- 总覆盖率 > 70%

## 运行命令
- pytest / vitest / vulture

## 严禁清单
- 引用 00 + 测试特有
```

---

**06-logging.md**（globs: backend/**/*.py）— 新增

```
# 日志规范

## 日志框架
- 标准 logging 模块（不引入 structlog）
- logger 命名约定：logger = logging.getLogger(__name__)

## 日志级别
- DEBUG: 因子计算中间值、K线数据量
- INFO: API 请求/响应、回测完成、订单执行
- WARNING: 降级处理（futu 不可用、TA-Lib fallback）
- ERROR: 异常捕获（含异常类型和上下文）

## 结构化字段
- 关键操作必须包含的字段（code, kline_type, strategy_name 等）

## 敏感信息过滤
- 禁止日志中出现：futu host/port、数据库路径、完整 K线 DataFrame

## 性能日志
- 因子计算耗时 > 1s 记录 WARNING
- 回测执行耗时 > 5s 记录 INFO

## 严禁清单
- ❌ print() 替代 logger
- ❌ 日志中记录完整 DataFrame（只记 shape + head）
- ❌ f-string 格式化（用 % 或 {} 占位符）
```

---

**07-security.md**（alwaysApply: true）— 新增

```
# 安全规范

## 输入验证
- API 路由必须校验必要参数（非空、类型、范围）
- Pydantic v2 模型（未来方向）

## SQL 安全
- 所有查询使用 ? 参数化占位符
- 禁止 f-string / 字符串拼接 SQL
- 业务代码禁止 import sqlite3（通过 Repository Protocol）

## 依赖安全
- 不引入 requirements.txt 之外的依赖
- 定期检查 pip-audit

## 外部服务
- futu-api 调用必须通过 FutuMarketDataRepository
- 禁止业务代码 import futu

## 严禁清单
- ❌ import sqlite3 在 domain 层
- ❌ import futu 在 domain/application 层
- ❌ 硬编码密码/密钥
```

---

**08-performance.md**（globs: backend/domains/**/*.py）— 新增

```
# 性能优化规范

## 因子计算
- TA-Lib 优先（fallback 手写实现）
- batch_compute 批量计算优于逐个 compute
- calculate_latest_score 只算最新行

## 数据库
- DuckDB 用于 OLAP（K线/因子矩阵）
- SQLite 用于 OLTP（配置/订单）
- 连接管理：with 或 finally 确保 close

## 回测引擎
- NumPy 向量化优于 Python for 循环
- 预分配数组（np.zeros 而非 append）

## 缓存策略
- K线缓存优先（SQLite → futu-api 回源）
- 因子矩阵缓存（DuckDB parquet）

## 严禁清单
- ❌ 因子函数中硬编码 TA-Lib（必须 _HAS_TALIB 判断）
- ❌ TA-Lib 已有的指标手写实现
- ❌ SQLite 连接不使用 with/finally
```

---

**09-rule-evolution.md**（description 触发）

```
# 规则进化 Meta-Rule

## 触发条件（8 类）
- T1~T8 触发器表

## 进化流程
- 命中 → 列出受影响 rule → 检查准确性 → 改/不改

## 关联
- arch-audit skill 辅助检查
```

---

#### 3.4 技能（Skills）大纲

| 技能 | 优先级 | 用途 | 触发方式 |
|------|--------|------|---------|
| **arch-audit** | 已有 | 架构合规性扫描（硬约束检测） | 手动 `/arch-audit` |
| **ci-trigger** | 已有 | CI 配置触发 | 自动 |
| **openapi-sync** | 已有（需修复） | OpenAPI spec 生成 + orval | 手动 |
| **code-review** | P0 新增 | 代码审查清单（DDD 分层/依赖注入/测试覆盖） | 手动 `/review` |
| **factor-validation** | P0 新增 | 因子校准验证（TA-Lib vs fallback） | 手动 `/validate-factor` |
| **consistency-check** | P1 新增 | 前后端类型一致性检查（枚举/字段/错误码） | 手动 `/check-consistency` |
| **performance-profile** | P1 新增 | 性能瓶颈分析（因子计算/回测耗时） | 手动 `/profile` |
| **api-doc-gen** | P2 新增 | 从路由自动生成 API 文档 | 手动 `/gen-api-doc` |

**code-review 技能核心检查项**：
1. Depends() 注入是否合规（grep 检测直接调用）
2. 跨领域调用是否通过 application service
3. 新增代码是否有对应测试
4. 错误码变更是否同步 4 处
5. 前后端类型是否对齐

**factor-validation 技能核心流程**：
1. 运行 `pytest tests/test_factor_talib_calibration.py -v`
2. 检查 TA-Lib 主实现误差 < 1e-10
3. 检查 fallback 误差 < 1e-4
4. 输出因子数量和健康度报告

**consistency-check 技能核心流程**：
1. 对比后端 entities 枚举值 vs 前端 types 定义
2. 对比后端 ApiErrorCode vs 前端 errorCodes
3. 对比后端路由路径 vs 前端 API 客户端路径
4. 输出不一致清单

---

### 四、迁移计划

| 步骤 | 工作量 | 说明 |
|------|--------|------|
| 1. 重写 00-project-overview | 30min | 删除所有 v1/v2 迁移标记，严禁清单集中 |
| 2. 重写 01-backend | 30min | 删除"已废"引用，数字改为命令 |
| 3. 重写 02-frontend | 30min | 精简到 300 行内 |
| 4. 重写 03-api-contract | 20min | 加 globs，错误码表改为命令生成 |
| 5. 重命名 04→git-workflow | 10min | 扩展分支策略 |
| 6. 重写 05-testing | 15min | 对齐实际测试目录 |
| 7. 新建 06-logging | 20min | |
| 8. 新建 07-security | 15min | |
| 9. 新建 08-performance | 15min | |
| 10. 重写 09-rule-evolution | 10min | 更新引用 |
| 11. 新建 code-review skill | 30min | |
| 12. 新建 factor-validation skill | 20min | |
| **总计** | **约 4h** | |

**建议执行顺序**：先做步骤 1-6（重写现有规则，2.5h），再做步骤 7-10（新增规则，1h），最后做步骤 11-12（新增技能，50min）。
