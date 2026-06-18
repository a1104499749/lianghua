# .trae 规则覆盖度评估与改进建议

**评估日期**: 2026-06-18  
**参考文档**: [Trae IDE 规则](https://docs.trae.cn/ide_rules) | [Trae IDE 技能](https://docs.trae.cn/ide_skills)  
**项目类型**: DDD 架构 + 量化开发（Python FastAPI + React TypeScript）

---

## 一、当前规则覆盖度分析

### 1.1 现有规则文件（7 个）

| 文件 | 名称 | alwaysApply | globs | 覆盖度评价 |
|------|------|-------------|-------|-----------|
| `00-project-overview.md` | 项目总览 | ✅ true | 无 | ⭐⭐⭐⭐⭐ 核心规则，定义清晰 |
| `01-backend-python.md` | 后端 Python/FastAPI 规范 | ❌ false | `backend/**/*.py` | ⭐⭐⭐⭐ 覆盖 DDD + FastAPI，缺日志/安全/性能 |
| `02-frontend-react.md` | 前端 React/TypeScript 规范 | ❌ false | `frontend/src/**/*.{ts,tsx}` | ⭐⭐⭐⭐⭐ V3 规范详细，覆盖全面 |
| `03-api-design.md` | API 设计契约规范 | ❌ false | 无 | ⭐⭐⭐⭐ 覆盖 RESTful + 响应格式，缺版本管理 |
| `04-git-commit.md` | Git 提交规范 | ❌ false | 无 | ⭐⭐⭐ 基础规范，缺分支策略 |
| `06-testing.md` | 测试规范 | ❌ false | `backend/tests/**/*.py` | ⭐⭐⭐ 覆盖后端测试，缺前端测试规范 |
| `07-rule-evolution.md` | 规则进化 | ❌ false | 无 | ⭐⭐⭐⭐ 规则维护流程清晰 |

### 1.2 官方推荐规则覆盖情况

| 官方推荐规则类型 | 当前覆盖 | 缺失内容 |
|----------------|---------|---------|
| 基础交互类 | ❌ 未覆盖 | 中文回答、代码注释语言、代码长度控制 |
| 通用编码类 | ⚠️ 部分覆盖 | 避免不必要的对象复制、并发控制 |
| 重构类 | ❌ 未覆盖 | 小步重构、测试保障、代码审查 |
| 代码可读性类 | ⚠️ 部分覆盖 | 命名约定、代码组织、注释规范 |
| 性能优化类 | ⚠️ 部分覆盖 | 内存优化、计算优化、并行优化 |

---

## 二、缺失规则建议（按优先级排序）

### 🔴 P0 - 立即新增（关键缺失）

#### 1. `08-logging.md` - 日志规范

**必要性**: ⭐⭐⭐⭐⭐  
**理由**: 量化项目需要详细的日志记录，特别是回测、交易等关键操作。当前规则完全没有日志规范。

**建议内容**:
```markdown
---
alwaysApply: false
globs: backend/**/*.py
---

# 后端日志规范

## 1. 日志级别定义
- DEBUG: 详细调试信息（因子计算中间结果、API 请求/响应）
- INFO: 关键业务事件（回测启动/完成、订单提交、数据更新）
- WARNING: 可恢复异常（缓存未命中、数据缺失）
- ERROR: 不可恢复错误（数据库连接失败、计算异常）

## 2. 结构化日志格式
```python
import structlog

logger = structlog.get_logger(__name__)
logger.info("backtest.started", strategy_id=id, start_date=start, end_date=end)
```

## 3. 敏感信息过滤
- ❌ 禁止记录股票代码以外的账户信息
- ❌ 禁止记录完整的 API Key（只记录前 4 位 + "***"）
- ✅ 记录操作类型、时间、结果

## 4. 性能日志
- 因子计算: 记录输入参数、计算时间、输出摘要
- 回测引擎: 记录总耗时、每步耗时、内存使用
- API 请求: 记录耗时、状态码、响应大小
```

---

#### 2. `09-security.md` - 安全规范

**必要性**: ⭐⭐⭐⭐  
**理由**: 虽是本地化部署，但仍需基本安全规范（输入验证、SQL 注入防护等）。

**建议内容**:
```markdown
---
alwaysApply: false
globs: backend/**/*.py
---

# 安全开发规范

## 1. 输入验证
- ✅ 所有 API 参数必须用 Pydantic v2 校验
- ✅ 股票代码必须正则校验: `^[0-9]{6}$`（A 股）
- ✅ 日期范围必须校验: start_date < end_date
- ❌ 禁止直接拼接 SQL（必须用参数化查询）

## 2. 依赖安全
- ✅ 新增依赖必须评审（更新 requirements.txt）
- ✅ 定期运行 `pip-audit` 检查漏洞
- ❌ 禁止使用已知漏洞的包版本

## 3. 错误处理
- ❌ 禁止向客户端返回堆栈信息
- ✅ 生产环境关闭 debug 模式
- ✅ 异常信息记录到日志，返回通用错误码
```

---

### 🟡 P1 - 建议新增（重要但非关键）

#### 3. `10-performance.md` - 性能优化规范

**必要性**: ⭐⭐⭐⭐  
**理由**: 量化计算对性能要求高，需要明确的性能优化规范。

**建议内容**:
```markdown
---
alwaysApply: false
globs: backend/**/*.py
---

# 性能优化规范

## 1. 因子计算优化
- ✅ 优先使用 TA-Lib C 扩展（比 pandas 快 10-100x）
- ✅ 批量计算: 一次计算多只股票，避免循环
- ✅ 缓存中间结果: `functools.lru_cache` 或 Redis
- ❌ 禁止在因子函数中打印日志（影响性能）

## 2. 数据库查询优化
- ✅ 使用 DuckDB 向量化查询（避免 row-by-row）
- ✅ 只查询需要的列（禁止 `SELECT *`）
- ✅ 使用索引: `CREATE INDEX idx_code_date ON kline(code, date)`

## 3. 回测引擎优化
- ✅ 使用 NumPy 向量化计算（避免 Python 循环）
- ✅ 预分配数组: `np.empty(n)` 而不是 `list.append`
- ⚠️ 必要时使用 Numba JIT（`@njit`）
```

---

#### 4. `11-code-review.md` - 代码审查规范

**必要性**: ⭐⭐⭐  
**理由**: 官方推荐，确保代码质量。

**建议内容**:
```markdown
---
alwaysApply: false
---

# 代码审查规范

## 1. 审查清单
- [ ] 遵循 DDD 分层架构（domain/application/infrastructure/presentation）
- [ ] 依赖注入使用 FastAPI Depends + Protocol
- [ ] Pydantic v2 语法
- [ ] 测试覆盖率 > 80%
- [ ] 无硬编码敏感信息
- [ ] 性能关键点已优化

## 2. 审查流程
1. 开发者提交 PR
2. 自动检查: `pnpm exec tsc/biome/vite build` + `pytest`
3. 人工审查: 架构合规性 + 代码质量
4. 审查通过后合并

## 3. 常见问题
- ❌ 业务逻辑写在 router 层 → 必须移到 application service
- ❌ domain 层直接 import infrastructure → 必须通过 Protocol
- ❌ 重复造轮子 → 优先使用 TA-Lib/现有库
```

---

### 🟢 P2 - 可选新增（锦上添花）

#### 5. `12-database.md` - DuckDB 使用规范

**必要性**: ⭐⭐⭐  
**理由**: 项目使用 DuckDB 作为本地数据库，需要规范使用方式。

#### 6. `13-websocket.md` - WebSocket 实时推送规范

**必要性**: ⭐⭐  
**理由**: 实时行情推送需要规范。

#### 7. `14-caching.md` - 缓存策略规范

**必要性**: ⭐⭐  
**理由**: K 线数据缓存策略需要统一。

---

## 三、规则组织优化建议

### 3.1 官方推荐目录结构

根据官方文档，推荐对规则做分层归类（最多 3 层嵌套）。

**建议的新目录结构**:
```
.trae/rules/
├── 00-project-overview.md              # 通用规则（保留）
├── backend/                            # 后端规则
│   ├── 01-backend-python.md            # Python/FastAPI 规范（移入）
│   ├── 08-logging.md                  # 日志规范（新增）
│   ├── 09-security.md                 # 安全规范（新增）
│   ├── 10-performance.md              # 性能优化（新增）
│   ├── 11-code-review.md              # 代码审查（新增）
│   ├── 12-database.md                 # DuckDB 规范（新增）
│   └── testing/
│       └── 06-testing.md              # 测试规范（移入）
├── frontend/                           # 前端规则
│   ├── 02-frontend-react.md           # React/TypeScript 规范（移入）
│   └── testing/
│       └── frontend-testing.md        # 前端测试规范（新增）
├── api/
│   └── 03-api-design.md               # API 设计规范（移入）
├── devops/
│   └── ci-rules.md                    # CI/CD 规范（新增）
└── workflow/                           # 工作流程规则
    ├── 04-git-commit.md               # Git 提交规范（移入）
    └── 07-rule-evolution.md           # 规则进化（移入）
```

### 3.2 规则文件命名优化

**当前问题**: 数字前缀（01、02...）在规则较多时难以维护。

**建议**: 使用语义化命名（官方示例也使用语义化命名）:
- `00-project-overview.md` → `project-overview.md`
- `01-backend-python.md` → `backend-python-fastapi.md`
- `02-frontend-react.md` → `frontend-react-typescript.md`

---

## 四、技能（Skill）建议

根据官方文档，技能适用于"按需调用的任务类能力"。

### 4.1 推荐新增的技能

| 技能名称 | 类型 | 适用场景 | 优先级 |
|---------|------|---------|--------|
| `code-review` | 项目技能 | 自动代码审查（架构合规性检查） | P0 |
| `factor-validation` | 项目技能 | 因子计算结果验证（TA-Lib 校准） | P0 |
| `performance-profiling` | 项目技能 | 性能瓶颈分析（因子计算/回测） | P1 |
| `api-doc-gen` | 项目技能 | 自动生成 API 文档（基于 FastAPI） | P1 |
| `test-generator` | 项目技能 | 自动生成测试用例 | P2 |
| `ddl-migration` | 项目技能 | 数据库 schema 迁移 | P2 |

### 4.2 技能开发建议

1. **跨项目通用能力** → 配置为**全局技能**（如代码风格检查）
2. **项目专属能力** → 配置为**项目技能**（如因子验证）
3. **工具类能力** → 通过 **MCP Server** 提供（如 futu-api 调用）

---

## 五、官方最佳实践对照检查

### 5.1 规则粒度控制 ✅

**当前状态**: 单条规则内容较多（如 `01-backend-python.md` 188 行），但逻辑清晰。

**建议**: 将大文件拆分为更小的规则（如将 `01-backend-python.md` 拆分为 `backend-python-fastapi.md` + `backend-dependency-injection.md` + `backend-factor-talib.md`）。

### 5.2 规则冲突规避 ✅

**当前状态**: 7 个规则文件之间无明显冲突。

**建议**: 在 `00-project-overview.md` 中明确"规则优先级"（如项目总览 > 后端规范 > 前端规范）。

### 5.3 路径引用规范 ✅

**当前状态**: 使用相对路径（如 `../../docs/API架构升级/...`）。

**建议**: 继续使用相对路径，但考虑使用更简洁的引用方式（如 `[v2 文档](docs/API架构升级/后端DDD重构迁移计划-v2.md)`）。

### 5.4 规则引用策略 ⚠️

**当前状态**: 规则之间互相引用（如 `02-frontend-react.md` 引用 `01-backend-python.md`）。

**建议**: 在规则开头明确"相关规则"（如 `## 相关规则: 01-backend-python.md §11`）。

### 5.5 新规则生效建议 ✅

**当前状态**: 已删除 `05-fastapi-migration.md`，避免冲突。

**建议**: 在 `07-rule-evolution.md` 中明确"新规则测试流程"。

### 5.6 存量代码适配建议 ⚠️

**当前状态**: 项目中仍有大量不符合规范的代码（如 `docs/bug_verification_report.md` 中列出的 19 个未解决 bug）。

**建议**: 明确"重构优先级"（如先修复 CRITICAL 级别的 bug，再修复 MEDIUM 级别）。

---

## 六、总结与行动计划

### 6.1 覆盖度评分

| 维度 | 评分 | 说明 |
|------|------|------|
| 架构规范 | ⭐⭐⭐⭐⭐ | DDD 分层、依赖注入、Application Service 定义清晰 |
| 编码规范 | ⭐⭐⭐⭐ | Python/TypeScript 规范覆盖全面 |
| 测试规范 | ⭐⭐⭐ | 后端测试覆盖，缺前端测试 |
| 日志规范 | ⭐ | 完全缺失 |
| 安全规范 | ⭐⭐ | 部分覆盖（严禁 `import sqlite3`），缺系统规范 |
| 性能规范 | ⭐⭐ | 部分覆盖（TA-Lib 优先），缺系统性能优化指南 |
| 代码质量 | ⭐⭐⭐ | 有代码审查流程，缺自动化工具 |
| **总评** | **⭐⭐⭐** | **覆盖度约 60%，需补充日志/安全/性能规范** |

### 6.2 行动计划

#### 第一阶段（1-2 天）- 新增 P0 规则
1. 创建 `08-logging.md` - 日志规范
2. 创建 `09-security.md` - 安全规范
3. 更新 `00-project-overview.md` - 添加"相关规则"引用

#### 第二阶段（3-5 天）- 新增 P1 规则
1. 创建 `10-performance.md` - 性能优化规范
2. 创建 `11-code-review.md` - 代码审查规范
3. 创建 `frontend-testing.md` - 前端测试规范

#### 第三阶段（1 周）- 规则组织优化
1. 重组 `.trae/rules/` 目录结构（按官方推荐）
2. 重命名规则文件（语义化命名）
3. 更新所有规则文件的互相引用

#### 第四阶段（2 周）- 技能开发
1. 开发 `code-review` 技能（自动架构合规性检查）
2. 开发 `factor-validation` 技能（TA-Lib 校准测试）
3. 集成到 CI/CD 流程

---

## 七、参考资源

### 7.1 官方文档
- [Trae IDE 规则](https://docs.trae.cn/ide_rules)
- [Trae IDE 技能](https://docs.trae.cn/ide_skills)
- [Agent Skills 开放生态](https://agentskills.io/home)

### 7.2 相关文档
- [docs/API架构升级/后端DDD重构迁移计划-v2.md](docs/API架构升级/后端DDD重构迁移计划-v2.md)
- [docs/API架构升级/前端DDD架构与各领域设计-v2.md](docs/API架构升级/前端DDD架构与各领域设计-v2.md)
- [docs/bug_verification_report.md](docs/bug_verification_report.md)
- [docs/rule_and_architecture_analysis.md](docs/rule_and_architecture_analysis.md)
