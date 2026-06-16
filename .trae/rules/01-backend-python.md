---
alwaysApply: false
globs: backend/**/*.py
description: 编写或修改后端 Python 代码时生效
---

# 后端 Python/Flask 开发规范

> **适用范围**：`backend/**/*.py`  
> **当前框架**：Flask（迁移目标：FastAPI）

## 1. 代码风格

### 1.1 命名规范

| 类型 | 规范 | 示例 |
|------|------|------|
| 文件名 | snake_case | `data_ops.py`, `api_utils.py` |
| 类名 | PascalCase | `DataCache`, `BacktestEngine`, `AlertEngine` |
| 函数/方法 | snake_case | `get_cached_kline()`, `save_backtest_result()` |
| 变量 | snake_case | `_cache`, `_futu_client_getter` |
| 常量 | UPPER_SNAKE_CASE | `KLINE_TYPE_PRIORITY`, `STOCK_CODES` |
| 蓝图变量 | `{module}_bp` | `data_ops_bp`, `alert_bp` |

### 1.2 模块级文档字符串

每个 API 蓝图文件必须有模块级 docstring，说明职责和路由列表：

```python
"""
数据操作 API 蓝图
- 一键获取所有股票数据
- 一键回测
- 单股票数据获取
- 股票数据统计
- 删除股票

统一响应格式: {code, data, error}
"""
```

### 1.3 依赖注入模式（全局引用 + setter）

由于 Flask 蓝图的加载顺序问题，使用全局变量 + setter 函数注入依赖：

```python
# 全局引用（由 app.py 注入）
_cache = None
_futu_client_getter = None

def set_data_ops_deps(cache, futu_client_getter, ...):
    global _cache, _futu_client_getter
    _cache = cache
    _futu_client_getter = futu_client_getter
```

## 2. API 路由开发规范

### 2.1 路由定义模板

```python
@{blueprint_name}.route('/api/{module}/{endpoint}', methods=['GET'])
@handle_api_exceptions  # 统一异常处理装饰器
def {function_name}():
    """简短描述
    
    支持参数:
      - param1: 说明（类型，必填/可选）
    
    返回:
      - data: 返回数据结构说明
    """
    # 1. 解析参数
    param = request.args.get('param')
    
    # 2. 参数校验
    if not param:
        return jsonify(api_error(ApiErrorCode.INVALID_PARAMS, "Missing param"))
    
    # 3. 业务逻辑（委托给引擎层）
    try:
        result = _some_engine.do_something(param)
        return jsonify(api_success(result))
    except SomeError as e:
        logger.error(f"Operation failed: {e}")
        return jsonify(api_error(ApiErrorCode.BUSINESS_ERROR, str(e)))
```

### 2.2 必须使用的工具函数

```python
from .api_utils import api_success, api_error, ApiErrorCode, handle_api_exceptions

# 成功：api_success(data, message="success")
return jsonify(api_success(results))

# 错误：api_error(code, message)
return jsonify(api_error(ApiErrorCode.INVALID_PARAMS, "Missing code"))

# 异常处理装饰器（自动 catch Exception → 返回错误响应）
@handle_api_exceptions
def some_endpoint():
    ...
```

### 2.3 JSON 响应中的 numpy 类型处理

项目已配置自定义 JSON 编码器（`app.py` 中的 `NumpyJSONProvider`），但建议在返回前显式转换：

```python
from core.models import to_json_safe  # 或内联在 app.py 的 to_json_safe()
return jsonify(to_json_safe(result_dict))
```

## 3. 数据操作规范

### 3.1 使用 DataCache 统一数据访问

```python
# ✅ 正确：通过 DataCache 访问数据
df = _cache.get_cached_kline(code, ktype)
_cache.save_kline(code, ktype, df)
_cache.get_fetch_log(code=code, limit=50)

# ❌ 错误：直接操作 SQLite
import sqlite3
conn = sqlite3.connect('data/quant_cache.db')  # 禁止！
```

### 3.2 富途客户端使用规范

```python
# 通过 getter 获取客户端实例（支持懒加载和重连）
client = _futu_client_getter()

# 检查返回值（富途 API 返回 (ok, data) 元组）
ok, df = client.get_history_kline(code, start=start, end=end, ktype=ktype)
if not ok or df.empty:
    return jsonify(api_error(...))
```

### 3.3 长耗时任务必须异步执行

对于可能超过 5 秒的操作（如 fetch_all、backtest_all），必须使用后台线程 + WebSocket 进度推送：

```python
def do_long_task():
    # 任务开始时广播进度
    if _broadcast_progress:
        _broadcast_progress({"task_id": "...", "progress": 0, "status": "running"})
    # ... 执行任务 ...
    # 完成时广播
    if _broadcast_progress:
        _broadcast_progress({"task_id": "...", "progress": 100, "status": "done"})

thread = threading.Thread(target=do_long_task, daemon=True)
thread.start()
return jsonify(api_success({"message": "Task started"}))
```

### 3.4 并发任务防重入

使用全局状态字典防止重复启动：

```python
_task_status = {"fetch_all": {"running": False, ...}}

if _task_status["fetch_all"]["running"]:
    return jsonify(api_error(ApiErrorCode.BUSINESS_ERROR, "Task already running"))
```

## 4. 日志规范

```python
import logging
logger = logging.getLogger(__name__)

logger.debug(f"[SmartFetch] {code}/{ktype}: 详细调试信息")     # 开发期详细日志
logger.info(f"Fetched {code}/{ktype}")                           # 关键操作记录
logger.warning(f"Quota check failed: {qe}")                     # 可恢复的警告
logger.error(f"Fetch stock error: {e}")                         # 错误信息
```

## 5. 禁止事项

- ❌ 禁止直接 `import sqlite3` 操作数据库（必须通过 `DataCache`）
- ❌ 禁止在前端可访问的路由中硬编码敏感信息（API Key、密码等）
- ❌ 禁止在路由函数中执行超过 30 秒的同步阻塞操作
- ❌ 禁止跳过参数校验直接将用户输入传入业务逻辑
- ❌ 禁止修改 `api_utils.py` 中的错误码定义（除非全栈同步更新）
- ❌ 禁止新增与已有蓝图路由冲突的端点（先检查现有路由表）

## 6. 业务模块边界规则（与前端协作）

> 本节定义后端职责边界，避免前后端职责混乱。前端对应规则见 `02-frontend-react.md` §7。

### 6.1 后端只做"远程 API 服务"——不涉及前端本地存储

- ✅ 允许：FastAPI 路由 + Pydantic Schema + 业务引擎调用 + 数据库（DataCache）
- ❌ 禁止：后端写 `localStorage` / `IndexedDB` / `sessionStorage` 相关代码
- ❌ 禁止：后端向前端 `window.*` 注入任何对象
- 原则：后端是无状态的 HTTP/WS 服务，不感知前端运行环境

### 6.2 业务转换（数据加工）放引擎层，不放路由层

```
[HTTP 请求]
   ↓
[API 路由层]  ← 仅做：参数解析 / 校验 / 调用引擎 / 包装响应
   ↓
[业务引擎层]  ← 业务逻辑 + 数据加工 + 缓存策略
   ↓
[数据访问层]  ← DataCache（SQLite）/ FutuClient（远程）
```

- ❌ 禁止：在 `@router.get/post` 函数体内写超过 30 行的业务逻辑
- ✅ 正确：路由调用 `engine.analyze(...)` 等单一职责的引擎方法
- 引擎层模块位置：`backend/core/`、`backend/strategies/`、`backend/factors/`、`backend/detectors/`、`backend/risk/`、`backend/alerts/`

### 6.3 第三方 API 调用统一收口

- 富途 API：仅 `backend/core/futu_client.py` 允许 import `futu` 相关包
- 其他外部 API：每个外部服务一个 `*_client.py` 模块（如 `quant_client.py`）
- ❌ 禁止：业务代码直接 import 第三方 SDK

### 6.4 WebSocket 与 HTTP 职责分离

- HTTP：负责请求-响应（一次性数据获取）
- WebSocket（`backend/web/ws.py`）：负责实时推送（行情 / 异动 / 进度）
- ❌ 禁止：HTTP 路由直接调用 ws 广播函数（通过 `set_*_deps()` 注入的回调解耦）
