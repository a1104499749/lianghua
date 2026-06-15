---
scene: git_message
---

# Git 提交信息规范

> **生效时机**：AI 生成 Git 提交信息时自动生效

## 1. 提交信息格式

```
<type>(<scope>): <subject>

<body>
```

### type（类型）

| type | 说明 | 使用场景 |
|------|------|----------|
| `feat` | 新功能 | 新增 API、新增页面、新模块 |
| `fix` | Bug 修复 | 修复错误码不一致、修复路由冲突 |
| `refactor` | 重构 | 代码结构调整，不影响功能 |
| `docs` | 文档 | 更新 README、API 架构分析文档 |
| `style` | 格式调整 | 空格、缩进、import 排序（不含逻辑变更） |
| `perf` | 性能优化 | 查询优化、缓存策略改进 |
| `test` | 测试 | 新增/修改测试用例 |
| `chore` | 构建/工具 | requirements.txt 变更、依赖更新 |

### scope（范围）

| scope | 说明 |
|-------|------|
| `backend` | 后端通用 |
| `api` | 后端 API 层（web/api/*.py） |
| `core` | 核心引擎层（core/*） |
| `frontend` | 前端通用 |
| `services` | 前端 Service 层 |
| `types` | 前端类型定义 |
| `components` | UI 组件 |
| `ws` | WebSocket 相关 |
| `config` | 配置文件 |
| `deps` | 依赖管理 |

## 2. subject 规范

- **使用中文**描述变更内容
- **不超过 50 个字符**
- **首字母小写**，不加句号
- **使用祈使语气**（"添加" 而不是 "添加了"）

**正确示例**：
- `feat(api): 新增因子 V2 批量计算接口`
- `fix(types): 修正前端 ApiErrorCode 与后端不一致问题`
- `refactor(backend): 统一蓝图路由前缀格式`

**错误示例**：
- `修改了一些bug` ❌（太模糊）
- `Fixed the alert bug` ❌（应使用中文）
- `fix: 修复了一个关于api的错误码不对的问题这个问题的原因是前端和后端的定义不一样导致的` ❌（太长）

## 3. body 规范（可选）

当 subject 不足以说明时，在空行后补充详细说明：

```
fix(api): 修复 /api/market_snapshot 路由冲突

该路由在 app.py 和 data_ops_bp 中重复定义，
Flask 后注册的会覆盖先注册的。
将 app.py 中的定义移至 data_ops_bp，统一入口。

影响范围:
- backend/web/app.py
- backend/web/api/data_ops.py
```

## 4. 多模块变更提交拆分原则

- 一个 commit 只做一件事
- 如果同时改了后端 API 和前端 Service，拆成两个 commit：
  - `feat(api): 新增 xxx 接口`
  - `feat(services): 对接 xxx 接口`
- 如果涉及多个独立 bug 修复，每个 bug 单独一个 commit

## 5. 特殊场景模板

### 5.1 修改前后端契约（API 类型同步）

```
sync(api, types): 同步 AlertRule 响应字段

后端新增了 created_at 字段，前端 types/alert.ts 同步更新。
参考 docs/API_ARCHITECTURE_ANALYSIS.md §2.1 类型不同步问题。
```

### 5.2 迁移相关（FastAPI）

```
migrate(api): 将 alerts.py 从 Flask Blueprint 迁移到 FastAPI Router

- 使用 Pydantic BaseMode 替代手动参数解析
- 保留统一响应格式 {code, data, message}
- 参考 docs/API_ARCHITECTURE_ANALYSIS.md 第 6 节实施细节
```
