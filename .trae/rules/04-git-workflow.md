---
alwaysApply: false
scene: git_message
---

# Git 工作流规范

## 提交格式

```
<type>(<scope>): <subject>

<body>
```

## type

| type | 说明 |
|---|---|
| feat | 新功能（新增 API / 新增页面 / 新模块） |
| fix | Bug 修复 |
| refactor | 重构（不影响功能） |
| docs | 文档 |
| style | 格式调整（无逻辑变更） |
| perf | 性能优化 |
| test | 测试 |
| chore | 构建/工具/依赖 |

## scope

| scope | 范围 |
|---|---|
| backend | 后端通用 |
| domain | `backend/domains/{x}/` |
| app | `backend/applications/{x}/` |
| infra | `backend/infrastructure/{x}/` |
| api | `backend/presentation/api/v1/` |
| frontend | 前端通用 |
| domains | `frontend/src/domains/{x}/` |
| shared | `frontend/src/shared/` |
| infra-fe | `frontend/src/infrastructure/` |
| ws | WebSocket |
| config | 配置文件 |
| deps | requirements.txt / package.json |
| docs | 文档 |
| ci | CI 配置 |
| rules | .trae 规则/技能 |

## subject 规范

- 中文，不超过 50 字
- 首字母小写，不加句号
- 祈使语气（"添加" 而非 "添加了"）

**正确**：
- `feat(domain): 新增 market_data K线拉取 domain service`
- `fix(api): 修正 /api/v1/portfolio/orders 400 错误`

**错误**：
- `修改了一些bug` ❌
- `Fixed the alert bug` ❌
- `feat: 修复了关于 api 错误码的问题` ❌（太长）

## body（可选）

subject 不够时，空行后补充：

```
fix(domain): 修复 K线复权计算偏差

domains/market_data/services.py 的复权因子缓存 key 缺少 period
维度，导致 1min 与 5min 复权因子互相覆盖。
```

## 单 commit 单一职责

- 后端 + 前端同时改，拆两个 commit
- 多个独立 bug，每个一个 commit
- API 契约变更单独 commit（方便前端对账）

## 分支策略

| 分支 | 用途 | 来源 |
|---|---|---|
| main | 稳定分支 | — |
| feature/{name} | 功能开发 | main |
| fix/{name} | Bug 修复 | main |
| refactor/{name} | 重构 | main |

合并前必须通过 ci-trigger 本地验证（`python .trae/skills/ci-trigger/scripts/run.py`）。

## 特殊模板

### API 契约同步
```
sync(api, infra-fe): 同步 AlertRule 响应字段

后端新增 created_at 字段，前端 orval 重新生成。
```

### 跨领域编排
```
feat(app): 新增 BacktestApplicationService 编排回测→风险→报告
```

### DDD 边界修正
```
refactor(domain): risk 从 strategy 拆出独立 contexts

ADR-004 明确 risk 独立为领域。
```

## Git 严禁事项

- ❌ subject 用英文（统一中文）
- ❌ 跨多个无关领域用单个 commit
- ❌ 引用已废除路径（`core/`、`web/api/`）
