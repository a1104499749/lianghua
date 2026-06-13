# 统一API规范文档

> 版本: V2.0 (统一化重构)
> 更新日期: 2026-06-13
> 状态: ✅ 已实施

---

## 一、架构总览

### 1.1 统一响应格式

**所有API必须遵循以下格式**：

```json
// 成功响应
{
  "code": 0,
  "data": { ... },
  "message": "success"
}

// 错误响应
{
  "code": 3001,
  "error": "资源不存在",
  "data": null
}
```

### 1.2 数据流架构

```
┌─────────────┐     ┌──────────────────┐     ┌──────────────┐
│   后端API    │ ──▶ │   apiClient      │ ──▶ │  Service层   │
│  {code,data} │     │  (自动解包+日志)  │     │  (纯净数据)   │
└─────────────┘     └──────────────────┘     └──────────────┘
```

---

## 二、统一错误码体系

### 2.1 错误码分类

| 分类 | 范围 | 说明 |
|------|------|------|
| 成功 | 0 | 操作成功 |
| 系统级 | -1, 1001-1005 | 服务器内部错误 |
| 参数错误 | 2001-2007 | 请求参数问题 |
| 数据不存在 | 3001-3007 | 资源未找到 |
| 业务逻辑 | 4001-4007 | 业务规则违反 |
| 权限错误 | 5001-5003 | 认证/授权问题 |
| 外部服务 | 6001-6003 | 第三方接口异常 |

### 2.2 完整错误码表

#### 系统级错误 (0xxx)

| 错误码 | 常量名 | 说明 | 前端提示 |
|--------|--------|------|----------|
| -1 | UNKNOWN | 未知错误 | "未知错误" |
| 1001 | INTERNAL_ERROR | 服务器内部错误 | "服务器内部错误" |
| 1002 | SERVICE_UNAVAILABLE | 服务暂不可用 | "服务暂不可用" |
| 1003 | TIMEOUT | 请求超时 | "请求超时，请稍后重试" |
| 1004 | DATABASE_ERROR | 数据库操作失败 | "数据库操作失败" |
| 1005 | CACHE_ERROR | 缓存操作失败 | "缓存操作失败" |

#### 参数/验证错误 (1xxx)

| 错误码 | 常量名 | 说明 | 前端提示 |
|--------|--------|------|----------|
| 2001 | INVALID_PARAMS | 参数无效 | "参数无效，请检查输入" |
| 2002 | VALIDATION_ERROR | 数据验证失败 | "数据验证失败" |
| 2003 | INVALID_STOCK_CODE | 无效股票代码 | "无效的股票代码" |
| 2004 | INVALID_DATE_RANGE | 无效日期范围 | "无效的日期范围" |
| 2005 | INVALID_KLINE_TYPE | 无效K线类型 | "无效的K线类型" |
| 2006 | MISSING_REQUIRED_FIELD | 缺少必填字段 | "缺少必填字段" |
| 2007 | PARAM_TYPE_ERROR | 参数类型错误 | "参数类型错误" |

#### 数据不存在 (2xxx)

| 错误码 | 常量名 | 说明 | 前端提示 |
|--------|--------|------|----------|
| 3001 | NOT_FOUND | 资源不存在 | "资源不存在" |
| 3002 | STOCK_NOT_FOUND | 股票不存在 | "股票不存在" |
| 3003 | DATA_NOT_FOUND | 数据不存在 | "数据不存在" |
| 3004 | KLINE_DATA_EMPTY | K线数据为空 | "K线数据为空" |
| 3005 | STATS_NOT_COMPUTED | 统计未计算 | "统计数据未计算，请先执行统计" |
| 3006 | RULE_NOT_FOUND | 规则不存在 | "规则不存在" |
| 3007 | ANNOTATION_NOT_FOUND | 标注不存在 | "标注不存在" |

#### 业务逻辑错误 (3xxx)

| 错误码 | 常量名 | 说明 | 前端提示 |
|--------|--------|------|----------|
| 4001 | BUSINESS_ERROR | 业务处理失败 | "业务处理失败" |
| 4002 | TASK_ALREADY_RUNNING | 任务运行中 | "任务正在运行中" |
| 4003 | TASK_NOT_RUNNING | 任务未运行 | "任务未在运行" |
| 4004 | CALCULATION_FAILED | 计算失败 | "计算失败" |
| 4005 | INSUFFICIENT_DATA | 数据量不足 | "数据量不足，无法完成计算" |
| 4006 | DUPLICATE_RESOURCE | 资源已存在 | "资源已存在" |
| 4007 | OPERATION_FAILED | 操作失败 | "操作失败" |

#### 权限/认证错误 (4xxx)

| 错误码 | 常量名 | 说明 | 前端提示 |
|--------|--------|------|----------|
| 5001 | UNAUTHORIZED | 未授权 | "未授权访问" |
| 5002 | FORBIDDEN | 权限不足 | "权限不足" |
| 5003 | RATE_LIMITED | 频率限制 | "请求过于频繁，请稍后再试" |

#### 外部服务错误 (5xxx)

| 错误码 | 常量名 | 说明 | 前端提示 |
|--------|--------|------|----------|
| 6001 | FUTU_API_ERROR | 富途API异常 | "富途接口异常" |
| 6002 | NETWORK_ERROR | 网络错误 | "网络连接失败，请检查网络" |
| 6003 | EXTERNAL_SERVICE_ERROR | 外部服务异常 | "外部服务异常" |

---

## 三、完整API清单

### 3.1 内联路由 (app.py) - 核心功能

| 方法 | 路径 | 功能 | 模块 | 统一格式 |
|------|------|------|------|---------|
| GET | `/` | 主页（原版） | 页面 | N/A |
| GET | `/react` | React页面 | 页面 | N/A |
| GET | `/react/<path>` | React静态资源 | 静态 | N/A |
| **GET** | **`/api/stocks`** | **获取股票列表** | 股票 | ⚠️ 待统一 |
| **GET** | **`/api/kline/<code>`** | **K线数据** | K线 | ⚠️ 待统一 |
| **GET** | **`/api/kline/<code>/with_ma`** | **K线+均线** | K线 | ⚠️ 待统一 |
| **GET/POST** | **`/api/backtest/<code>`** | **执行回测** | 回测 | ⚠️ 待统一 |
| **GET** | **`/api/anomaly/<code>`** | **异常检测** | 分析 | ⚠️ 待统一 |
| **GET** | **`/api/capital_flow/<code>`** | **资金流向** | 资金 | ⚠️ 待统一 |
| **GET** | **`/api/anomaly_detail/<code>`** | **异常详情** | 分析 | ⚠️ 待统一 |
| **GET** | **`/api/industry/<code>`** | **行业分析** | 行业 | ⚠️ 待统一 |
| **GET** | **`/api/industry/<code>/analysis`** | **龙头分析** | 行业 | ⚠️ 待统一 |
| **GET** | **`/api/industry/<code>/volume`** | **板块放量** | 行业 | ⚠️ 待统一 |
| **GET** | **`/api/multi_period/<code>`** | **多周期分析** | 分析 | ⚠️ 待统一 |
| **POST** | **`/api/market_snapshot`** | **市场快照** | 市场 | ⚠️ 待统一 |
| **GET/POST** | **`/api/optimize/<code>`** | **参数优化** | 优化 | ⚠️ 待统一 |
| **GET** | **`/api/ws/status`** | **WebSocket状态** | 系统 | ⚠️ 待统一 |
| **GET** | **`/api/scheduler/tasks`** | **调度任务列表** | 系统 | ⚠️ 待统一 |
| **POST** | **`/api/scheduler/start`** | **启动调度器** | 系统 | ⚠️ 待统一 |
| **POST** | **`/api/scheduler/stop`** | **停止调度器** | 系统 | ⚠️ 待统一 |

**小计: 20 个API**

---

### 3.2 指标蓝图 (indicators.py) - 技术指标

| 方法 | 路径 | 功能 | 统一格式 |
|------|------|------|---------|
| **GET** | **`/api/indicator/<code>`** | **获取指标数据** | ⚠️ 待统一 |

**小计: 1 个API**

---

### 3.3 预警蓝图 (alerts.py) - 预警管理

| 方法 | 路径 | 功能 | 统一格式 |
|------|------|------|---------|
| **GET** | **`/api/alert/rules`** | **获取规则列表** | ⚠️ 待统一 |
| **POST** | **`/api/alert/rule`** | **创建规则** | ⚠️ 待统一 |
| **DELETE** | **`/api/alert/rule/<id>`** | **删除规则** | ⚠️ 待统一 |
| **PUT** | **`/api/alert/rule/<id>/toggle`** | **切换启用状态** | ⚠️ 待统一 |
| **GET** | **`/api/alert/history`** | **预警历史** | ⚠️ 待统一 |

**小计: 5 个API**

---

### 3.4 统计蓝图 (stats.py) - 统计分析 ✅ 已统一

| 方法 | 路径 | 功能 | 统一格式 |
|------|------|------|---------|
| GET | `/api/stats/<code>` | P0+P1基础统计 | ✅ 已完成 |
| GET | `/api/stats/<code>/intraday` | 分时统计 | ✅ 已完成 |
| POST | `/api/stats/<code>/custom` | 自定义统计 | ✅ 已完成 |
| GET | `/api/stats/<code>/granularity` | 粒度统计 | ✅ 已完成 |
| GET | `/api/annotations/<code>` | 获取标注 | ✅ 已完成 |
| POST | `/api/annotations/<code>` | 添加标注 | ✅ 已完成 |
| DELETE | `/api/annotations/<code>/<id>` | 删除标注 | ✅ 已完成 |
| GET | `/api/data_summary` | 数据概览 | ✅ 已完成 |
| GET | `/api/fetch_log` | 拉取日志 | ✅ 已完成 |
| GET | `/api/stats/<code>/support_resistance` | P2支撑压力位 | ✅ 已完成 |
| GET | `/api/stats/<code>/volume_spike_backtest` | P2放量回测 | ✅ 已完成 |
| GET | `/api/stats/<code>/intraday_layered` | P3分钟分层 | ✅ 已完成 |
| DELETE | `/api/stats/<code>/clear` | 清理统计 | ✅ 已完成 |
| POST | `/api/stats/<code>/recalculate` | 重新计算 | ✅ 已完成 |

**小计: 14 个API**

---

### 3.5 数据操作蓝图 (data_ops.py) - 数据管理

| 方法 | 路径 | 功能 | 统一格式 |
|------|------|------|---------|
| **POST** | **`/api/fetch_stock`** | **拉取单只股票** | ⚠️ 待统一 |
| **POST** | **`/api/fetch_all`** | **全量拉取** | ⚠️ 待统一 |
| **GET** | **`/api/fetch_status`** | **拉取状态** | ⚠️ 待统一 |
| **POST** | **`/api/fetch_cancel`** | **取消拉取** | ⚠️ 待统一 |
| **GET** | **`/api/data_coverage`** | **数据覆盖情况** | ⚠️ 待统一 |
| **POST** | **`/api/backtest_all`** | **全量回测** | ⚠️ 待统一 |

**小计: 6 个API**

---

### 3.6 风险蓝图 (risk.py) - 风控管理

| 方法 | 路径 | 功能 | 统一格式 |
|------|------|------|---------|
| **GET** | **`/api/risk/config`** | **获取配置** | ⚠️ 待统一 |
| **POST** | **`/api/risk/config`** | **更新配置** | ⚠️ 待统一 |
| **POST** | **`/api/risk/reset`** | **重置配置** | ⚠️ 待统一 |
| **GET** | **`/api/risk/presets`** | **预设方案** | ⚠️ 待统一 |
| **POST** | **`/api/risk/apply_preset`** | **应用预设** | ⚠️ 待统一 |

**小计: 5 个API**

---

### 3.7 因子蓝图 (factors.py) - 因子分析

| 方法 | 路径 | 功能 | 统一格式 |
|------|------|------|---------|
| **GET** | **`/api/factors/list`** | **因子列表** | ⚠️ 待统一 |
| **POST** | **`/api/factors/calculate`** | **计算因子** | ⚠️ 待统一 |
| **POST** | **`/api/factors/ic_analysis`** | **IC分析** | ⚠️ 待统一 |
| **POST** | **`/api/factors/layer_backtest`** | **分层回测** | ⚠️ 待统一 |
| **POST** | **`/api/factors/factor_decay`** | **因子衰减** | ⚠️ 待统一 |
| **POST** | **`/api/factors/pick_stocks`** | **多因子选股** | ⚠️ 待统一 |
| **POST** | **`/api/factors/clear_cache`** | **清除缓存** | ⚠️ 待统一 |

**小计: 7 个API**

---

### 3.8 交易记录蓝图 (trade_records.py) - 交易管理

| 方法 | 路径 | 功能 | 统一格式 |
|------|------|------|---------|
| **GET** | **`/api/trades`** | **交易记录列表** | ⚠️ 待统一 |
| **GET** | **`/api/trades/summary`** | **交易摘要** | ⚠️ 待统一 |
| **GET** | **`/api/trades/stock/<code>`** | **股票交易记录** | ⚠️ 待统一 |
| **GET** | **`/api/trades/holdings`** | **持仓记录** | ⚠️ 待统一 |
| **GET** | **`/api/trades/kline_markers/<code>`** | **K线标记** | ⚠️ 待统一 |
| **POST** | **`/api/trades/sync`** | **同步交易** | ⚠️ 待统一 |

**小计: 6 个API**

---

### 3.9 财务蓝图 (finance.py) - 财务数据

| 方法 | 路径 | 功能 | 统一格式 |
|------|------|------|---------|
| **GET** | **`/api/finance/<code>/income`** | **利润表** | ⚠️ 待统一 |
| **GET** | **`/api/finance/<code>/balance`** | **资产负债表** | ⚠️ 待统一 |
| **GET** | **`/api/finance/<code>/cashflow`** | **现金流量表** | ⚠️ 待统一 |
| **GET** | **`/api/finance/<code>/profile`** | **公司概况** | ⚠️ 待统一 |
| **POST** | **`/api/finance/<code>/sync`** | **同步财务** | ⚠️ 待统一 |
| **GET** | **`/api/finance/<code>/overview`** | **综合概览** | ⚠️ 待统一 |

**小计: 6 个API**

---

## 四、API统计汇总

| 模块 | API数量 | 已统一 | 待统一 | 完成率 |
|------|---------|--------|--------|--------|
| app.py (核心) | 20 | 0 | 20 | 0% |
| indicators.py | 1 | 0 | 1 | 0% |
| alerts.py | 5 | 0 | 5 | 0% |
| stats.py | 14 | 14 | 0 | **100%** ✅ |
| data_ops.py | 6 | 0 | 6 | 0% |
| risk.py | 5 | 0 | 5 | 0% |
| factors.py | 7 | 0 | 7 | 0% |
| trade_records.py | 6 | 0 | 6 | 0% |
| finance.py | 6 | 0 | 6 | 0% |
| **总计** | **70** | **14** | **56** | **20%** |

---

## 五、使用指南

### 5.1 后端开发规范

```python
from api_utils import api_success, api_error, ApiErrorCode, handle_api_exceptions

# 方式1: 直接返回标准格式
@app.route('/api/example')
def example_api():
    data = {"name": "test"}
    return jsonify(api_success(data))

# 方式2: 使用装饰器自动处理异常
@app.route('/api/example')
@handle_api_exceptions
def example_api():
    # 如果抛出异常，自动转换为标准错误响应
    result = some_calculation()
    return jsonify(api_success(result))

# 方式3: 返回明确的错误
@app.route('/api/example')
def example_api():
    if not validate_params():
        return jsonify(api_error(ApiErrorCode.INVALID_PARAMS, "参数无效"))
    
    try:
        data = do_something()
        return jsonify(api_success(data))
    except Exception as e:
        return jsonify(api_error(ApiErrorCode.INTERNAL_ERROR, str(e)))
```

### 5.2 前端调用规范

```typescript
import apiClient from '@/services/apiClient';
import { ApiErrorCode } from '@/types/errorCodes';

try {
  // apiClient自动解包{code, data}，直接返回data
  const data = await apiClient.get<DataType>('/api/example');
  
  // 直接使用数据，无需.data.data
  console.log(data.name);
  
} catch (error) {
  // 统一的错误结构
  if ((error as any).isApiError) {
    const code = (error as any).apiCode;
    
    // 根据错误码做不同处理
    switch (code) {
      case ApiErrorCode.STOCK_NOT_FOUND:
        // 显示"股票不存在"提示
        break;
      case ApiErrorCode.STATS_NOT_COMPUTED:
        // 提示用户先执行统计
        break;
      default:
        // 显示通用错误
        break;
    }
  }
}
```

### 5.3 错误处理最佳实践

```typescript
// 全局错误处理（在App.tsx或ErrorBoundary中）
function handleApiError(error: unknown): string {
  if (!(error as any)?.isApiError) {
    return '发生未知错误'; // 非API错误
  }
  
  const apiError = error as { apiCode: number; message: string };
  
  // 使用统一的错误消息映射
  return getErrorMessage(apiError.apiCode, apiError.message);
}
```

---

## 六、迁移计划

### Phase 1 (已完成)
- [x] 创建统一错误码体系 (api_utils.py + errorCodes.ts)
- [x] 重构前端apiClient (自动解包+统一错误处理)
- [x] 统计模块 (stats.py) 14个API全部统一

### Phase 2 (进行中)
- [ ] 核心模块 (app.py) 20个API统一
- [ ] 预警模块 (alerts.py) 5个API统一

### Phase 3 (待执行)
- [ ] 数据操作 (data_ops.py) 6个API统一
- [ ] 因子分析 (factors.py) 7个API统一
- [ ] 交易记录 (trade_records.py) 6个API统一
- [ ] 财务数据 (finance.py) 6个API统一
- [ ] 风控管理 (risk.py) 5个API统一
- [ ] 技术指标 (indicators.py) 1个API统一

---

## 七、文件清单

### 新增文件
| 文件路径 | 用途 |
|---------|------|
| `backend/web/api/api_utils.py` | 后端统一响应处理模块 |
| `backend/web/frontend/src/types/errorCodes.ts` | 前端统一错误码定义 |

### 修改文件
| 文件路径 | 修改内容 |
|---------|---------|
| `backend/web/frontend/src/services/apiClient.ts` | 集成统一错误码+增强日志 |
| `backend/web/frontend/src/services/statsService.ts` | 移除手动解包（使用apiClient自动解包）|
| `backend/web/frontend/src/types/api.ts` | ApiResponse类型定义 |
| `backend/web/api/stats.py` | 使用统一响应格式（已完成）|

---

## 八、测试清单

### 单元测试
- [ ] api_success() 返回正确格式
- [ ] api_error() 包含正确的code和error字段
- [ ] get_error_message() 正确映射错误码
- [ ] paginated_response() 生成分页信息

### 集成测试
- [ ] 前端apiClient正确解包{code, data}格式
- [ ] 前端正确处理各种错误码场景
- [ ] 控制台输出符合预期的日志格式

### E2E测试
- [ ] 所有已统一API的CRUD操作正常
- [ ] 错误场景显示友好的中文提示
- [ ] 网络异常时显示"网络连接失败"

---

**文档维护**: 此文档应与代码同步更新，每次新增或修改API时需更新此文档。
