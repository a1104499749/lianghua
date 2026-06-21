# RFC-0001: WebSocket 广播层解耦

> 状态：**proposed** → **accepted** → **in-progress** → **done**
> 创建：2026-06-21
> 作者：AI + 用户联合设计
> 类型：架构重构

---

## 1. 问题陈述（Problem Statement）

### 1.1 当前架构违例

[backend/applications/factor/async_service.py:30](file:///i:/Project/lianghua/backend/applications/factor/async_service.py#L30) 直接 import presentation 层：

```python
from presentation import ws as ws_broadcast
```

这违反了 [`.trae/rules/00-project-overview.md`](../trae/rules/00-project-overview.md) 的全局硬约束：

> 4. **跨领域必须用 application service 编排**，domain service 不可跨领域直接调用

虽然 `async_service` 是 application 层（不是 domain），但**方向是反的**：application → infrastructure/domain → presentation 是单向向下的依赖，反向依赖 presentation 破坏了 DDD 分层。

### 1.2 副作用

#### 副作用 A：循环 import

```
applications/factor/async_service.py
    └─ from presentation import ws
        └─ presentation/__init__.py
            └─ from .main import app
                └─ presentation.api.v1.factors
                    └─ from applications.factor.async_service import FactorAsyncService  ← 循环！
```

启动时 uvicorn 通过 [start.py:919](file:///i:/Project/lianghua/start.py#L919) 加载 `backend.presentation.main:app` 时，依赖图能正常解析（因为 `presentation` 是入口），但单独 import `applications.factor.async_service` 时会触发完整链路失败。

#### 副作用 B：测试困难

任何针对 `async_service` 的单元测试都必须 mock 整个 `presentation` 树（包括 FastAPI app、middleware、router），导致测试 setup 复杂且脆弱。

#### 副作用 C：`presentation/ws.py` 职责过载

[presentation/ws.py](file:///i:/Project/lianghua/backend/presentation/ws.py) 同时承担三种身份：

| 身份 | 内容 | 应在层 |
|------|------|--------|
| 基础设施（连接池 + 广播） | `_ws_clients` / `_ws_lock` / `register` / `unregister` / `broadcast` / `_to_json_safe` | `infrastructure/realtime/` |
| 业务编排（类型化包装） | `broadcast_progress` / `broadcast_anomaly` / `broadcast_backtest_result` / `broadcast_alert` / `broadcast_signal_alert` / `broadcast_event_detected` | `applications/realtime/` |
| API 路由 | `ws_router` / `websocket_endpoint` | `presentation/api/` |

混在一起让"广播"逻辑变成了"依赖 presentation 的事"。

### 1.3 根因分析

设计 v2.7 时已发现这个问题（见 [domains/alert/notifier.py:18-54](file:///i:/Project/lianghua/backend/domains/alert/notifier.py#L18-L54)），并为 **alert 域** 实现了 Protocol 注入模式：

```python
class AlertBroadcaster(Protocol):
    def __call__(self, code: str, rule_name: str, rule_id: str,
                 trigger_data: dict, trigger_time: str) -> None: ...
```

**但 `factor/async_service` 没有复用这个模式**，v3.5 重构 futu 模块时也未触及此问题，导致违例持续存在。

---

## 2. 解决方案（Solution）

### 2.1 复用 v2.7 模式

将 [domains/alert/notifier.py](file:///i:/Project/lianghua/backend/domains/alert/notifier.py) 的 Protocol 注入模式推广到 `factor/async_service`：

```
async_service.__init__(
    ...,
    progress_broadcaster: ProgressBroadcaster,  # 通过 Protocol 注入
)
```

调用方（`deps.py`）负责把具体实现注入：
```python
get_factor_async_service() → FactorAsyncService(
    progress_broadcaster=ProgressBroadcasterImpl(),  # deps.py 装配
)
```

### 2.2 把 `presentation/ws.py` 三层分离

按职责切分到三层：

```
infrastructure/realtime/
├── ws_hub.py            # 连接池 + 广播 + numpy 转换
└── protocols.py         # 6 个 Protocol 接口

applications/realtime/
└── broadcasters.py      # 6 个类型化实现（包装 ws_hub.broadcast）

presentation/api/
└── ws_router.py         # FastAPI 路由（调 ws_hub.register/unregister）
```

### 2.3 不写兼容层

- ❌ 不写 `compat.py` / `shim.py` 转发
- ❌ 不在 `presentation/ws.py` 留 `from infrastructure.realtime import ws_hub as ws` 别名
- ❌ 不在旧函数加 `DeprecationWarning`
- ✅ **硬切换**：所有调用方一起改，旧 import 路径在改动完成后**完全消失**

---

## 3. 目标依赖图

**Before**：
```
async_service ──→ presentation.ws (循环)
   ↑                    │
   └────────────────────┘
```

**After**：
```
async_service ──[Protocol]──→ applications.realtime.broadcasters
                                    │
                                    └─→ infrastructure.realtime.ws_hub
                                                ↑
                                       presentation.api.ws_router ─┘
                                       (合法方向：presentation → infrastructure)
```

---

## 4. 设计决策记录

| 决策 | 选择 | 备选 | 理由 |
|------|------|------|------|
| 注入入口 | `deps.py` 直接 `new()` | 事件总线 / Hub 单例 | 简单直接，与 factor/alert 已有惯例一致 |
| broadcaster 实现模式 | 直接 `import ws_hub` | Protocol + 适配器 / 事件总线 | 工作量最小，足够解耦 |
| `presentation/ws.py` 路径 | 移到 `presentation/api/ws_router.py` | 保留 `presentation/ws.py` | 路径名与职责一致；`ws_router` 是 API 路由 |
| 协议签名 | 与旧 `presentation.ws.broadcast_*` 一致 | 重新设计 | 避免前端 payload 格式破坏 |

---

## 5. 执行步骤（10 步）

| # | 动作 | 文件 |
|---|------|------|
| 1 | 新建 | `infrastructure/realtime/ws_hub.py`（搬迁自 presentation/ws.py L28-115） |
| 2 | 新建 | `infrastructure/realtime/protocols.py`（6 个 Protocol，签名与旧 broadcast_* 一致） |
| 3 | 新建 | `applications/realtime/broadcasters.py`（6 个实现类，包装 ws_hub.broadcast） |
| 4 | 修改 | `applications/factor/async_service.py`（删 presentation import，构造注入 broadcaster） |
| 5 | 修改 | `presentation/deps.py`（注入 ProgressBroadcasterImpl / AlertBroadcasterImpl） |
| 6 | 修改 | `presentation/main.py`（include_router 改用新 ws_router） |
| 7 | 迁移 | `presentation/ws.py` → `presentation/api/ws_router.py`（只留路由 + register/unregister 反向调用） |
| 8 | 验证 | 5 个验收点（见 §6） |
| 9 | 扫尾 | `grep` 确认旧 `presentation.ws` 引用仅在合法方向 |
| 10 | 文档 | 写对话日记 + 更新 architecture 文档 |

---

## 6. 验收标准（Acceptance Criteria）

### 6.1 静态验收（代码层面）

- [ ] **AC-1**：`grep -rn "from presentation import ws\b|import presentation\.ws\b" backend/ --include="*.py"` 结果为空
- [ ] **AC-2**：`applications/factor/async_service.py` 顶部 import 列表**不出现**字符串 `presentation`
- [ ] **AC-3**：`presentation/ws.py` 已删除（或仅含 deprecated stub，且无 import 引用）
- [ ] **AC-4**：`backend/infrastructure/realtime/` 目录存在
- [ ] **AC-5**：`backend/applications/realtime/` 目录存在
- [ ] **AC-6**：`presentation/api/ws_router.py` 存在
- [ ] **AC-7**：Protocol 签名 6 个，全部在 `infrastructure/realtime/protocols.py` 定义

### 6.2 动态验收（运行时）

- [ ] **AC-8**：`python -c "import applications.factor.async_service"` 单独可 import（不触发 presentation 链路）
- [ ] **AC-9**：`python -c "import presentation.main"` 单独可 import（不再有循环 import 风险）
- [ ] **AC-10**：`start.py --dev` 启动后，FastAPI 日志无 `ImportError`
- [ ] **AC-11**：FastAPI 启动后，`ws://localhost:5023/ws`（或实际端口）能接受连接
- [ ] **AC-12**：`POST /api/v1/factor/calc-async` 调用后，已连接的 WebSocket 客户端能收到 `factor_calc_progress` 事件（payload 字段与重构前一致）

### 6.3 行为验收（功能层面）

- [ ] **AC-13**：因子异步计算进度推送功能（type=`factor_calc_progress`）正常
- [ ] **AC-14**：告警触发推送功能（type=`alert`）正常
- [ ] **AC-15**：因子信号推送功能（type=`signal_alert`）正常
- [ ] **AC-16**：事件检测推送功能（type=`signal_alert`，来自 event_row）正常
- [ ] **AC-17**：原有 numpy 类型在 payload 中正确转换（与重构前一致）

### 6.4 反向验证（确认没有遗漏）

- [ ] **AC-18**：`grep -rn "ws_broadcast\.broadcast" backend/ --include="*.py"` 结果为空
- [ ] **AC-19**：`grep -rn "from presentation import" backend/applications/ --include="*.py"` 结果为空
- [ ] **AC-20**：`grep -rn "from presentation import" backend/domains/ --include="*.py"` 结果为空
- [ ] **AC-21**：`tests/` 目录中所有 mock `presentation.ws` 的测试都已更新

### 6.5 架构验收（DDD 一致性）

- [ ] **AC-22**：依赖方向正确：`presentation → applications → infrastructure → domains`（无反向）
- [ ] **AC-23**：6 个 broadcaster Protocol 全部在 `infrastructure/realtime/protocols.py` 单一处定义
- [ ] **AC-24**：6 个 broadcaster 实现全部在 `applications/realtime/broadcasters.py` 单一处定义
- [ ] **AC-25**：无 compat / shim / 转发层

---

## 7. 风险登记表

| ID | 风险 | 等级 | 缓解措施 | 责任人 |
|----|------|------|----------|--------|
| R-1 | 旧测试 mock `presentation.ws` 失败 | 中 | 步骤 9 同步更新所有测试 | AI |
| R-2 | 6 个 `broadcast_*` 函数调用方太多 | 中 | Protocol 签名不变，调用方只改 import 路径 | AI |
| R-3 | 启动后 WebSocket 连接异常 | 低 | 单元测试覆盖 register/unregister | AI + 用户手动验证 |
| R-4 | `_to_json_safe` numpy 转换逻辑丢失 | 低 | 搬迁时**逐行**保留 | AI |
| R-5 | 引入新依赖 | 低 | 仅用 Python 标准库 | AI |

---

## 8. 状态追踪

| 阶段 | 状态 | 备注 |
|------|------|------|
| 问题分析 | ✅ done | §1 |
| 方案设计 | ✅ done | §2-4 |
| 执行步骤定义 | ✅ done | §5 |
| 验收标准定义 | ✅ done | §6 |
| 实施 | ⏳ pending | 见 todos |
| 验收 | ⏳ pending | 见 §6 25 项 AC |

---

## 9. 参考资料

- [`.trae/rules/00-project-overview.md`](../trae/rules/00-project-overview.md) - 项目总览（DDD 硬约束）
- [`backend/domains/alert/notifier.py`](file:///i:/Project/lianghua/backend/domains/alert/notifier.py) - 最佳实践参考
- [`backend/presentation/ws.py`](file:///i:/Project/lianghua/backend/presentation/ws.py) - 重构前的源文件
- [`backend/applications/factor/async_service.py`](file:///i:/Project/lianghua/backend/applications/factor/async_service.py) - 重构对象
- [`docs/architecture/V3_ARCHITECTURE_REDESIGN.md`](../architecture/V3_ARCHITECTURE_REDESIGN.md) - 整体架构设计

---

## 10. 变更日志

| 日期 | 变更 | 作者 |
|------|------|------|
| 2026-06-21 | 创建 RFC，定义问题、方案、验收标准 | AI + 用户 |
