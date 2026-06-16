---
scene: git_message
---

# Git 提交信息规范

依据：[docs/API架构升级/后端DDD重构迁移计划-v2.md](../../docs/API架构升级/后端DDD重构迁移计划-v2.md) + requirements.txt。

## 1. 格式

```
<type>(<scope>): <subject>

<body>
```

### type

| type | 说明 |
|---|---|
| `feat` | 新功能（新增 API / 新增页面 / 新模块） |
| `fix` | Bug 修复 |
| `refactor` | 重构（不影响功能） |
| `docs` | 文档 |
| `style` | 格式调整（无逻辑变更） |
| `perf` | 性能优化 |
| `test` | 测试 |
| `chore` | 构建/工具/依赖 |

### scope（v2 路径）

| scope | 范围 |
|---|---|
| `backend` | 后端通用 |
| `domain` | `backend/domains/{x}/` |
| `app` | `backend/applications/{x}/` |
| `infra` | `backend/infrastructure/{x}/` |
| `api` | `backend/presentation/api/v1/` |
| `frontend` | 前端通用 |
| `domains` | `frontend/src/domains/{x}/` |
| `shared` | `frontend/src/shared/` |
| `infra-fe` | `frontend/src/infrastructure/` |
| `ws` | WebSocket |
| `config` | 配置文件 |
| `deps` | `requirements.txt` |
| `docs` | 文档 |
| `ci` | `.gitlab-ci.yml` / `.gitea-ci/` |

## 2. subject 规范

- 中文
- 不超过 50 字
- 首字母小写
- 不加句号
- 祈使语气（"添加" 而非 "添加了"）

**正确**：
- `feat(domain): 新增 market_data K线拉取 domain service`
- `fix(api): 修正 /api/v1/portfolio/orders 400 错误`
- `refactor(backend): 从 set_xxx_deps 迁移到 FastAPI Depends`

**错误**：
- `修改了一些bug` ❌
- `Fixed the alert bug` ❌
- `feat: 修复了关于 api 错误码的问题` ❌（太长）

## 3. body（可选）

subject 不够时，空行后补充：

```
fix(domain): 修复 K线复权计算偏差

domains/market_data/services.py 的复权因子缓存 key 缺少 period
维度，导致 1min 与 5min 复权因子互相覆盖。

影响:
- backend/domains/market_data/services.py
- backend/tests/test_market_data.py
```

## 4. 单 commit 单一职责

- 后端 + 前端同时改，拆两个 commit
- 多个独立 bug，每个一个 commit
- API 契约变更单独 commit（方便前端对账）

## 5. 特殊模板

### 5.1 API 契约同步

```
sync(api, infra-fe): 同步 AlertRule 响应字段

后端新增 created_at 字段，前端 orval 重新生成。
```

### 5.2 跨领域编排

```
feat(app): 新增 BacktestApplicationService 编排回测→风险→报告
```

### 5.3 DDD 边界修正

```
refactor(domain): risk 从 strategy 拆出独立 contexts

v2 §2.2 ADR-004 明确 risk 独立为第 7 领域。
原 domains/strategy/risk/* 全部迁移到 domains/risk/。
```

### 5.4 严禁事项

- ❌ 在 subject 里用英文（与项目一致中文）
- ❌ 跨多个无关领域用单个 commit
- ❌ 把 `core/` 路径写入 commit（已废）
- ❌ 把 `/api/xxx` 路径写入 commit（必须 `/api/v1/xxx`）
