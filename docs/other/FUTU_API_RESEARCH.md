# Futu OpenD API 调研报告

> 调研日期：2026-05-14 | API 文档版本：v10.5 | Python SDK 版本：futu-api 10.5.6508

## 1. 行情数据接口

### 1.1 历史K线

- **接口**: `request_history_kline(code, start=None, end=None, ktype=KLType.K_DAY, autype=AuType.QFQ, fields=[KL_FIELD.ALL], max_count=1000, page_req_key=None, extended_time=False, session=Session.NONE)`
- **支持的K线周期 (KLType)**:

| 周期 | 枚举值 | 说明 |
|------|--------|------|
| 1分钟 | K_1M | |
| 3分钟 | K_3M | |
| 5分钟 | K_5M | |
| 10分钟 | K_10M | |
| 15分钟 | K_15M | |
| 30分钟 | K_30M | |
| 60分钟 | K_60M | |
| 120分钟 | K_120M | 2小时 |
| 180分钟 | K_180M | 3小时 |
| 240分钟 | K_240M | 4小时 |
| 日K | K_DAY | |
| 周K | K_WEEK | |
| 月K | K_MON | |
| 季K | K_QUARTER | |
| 年K | K_YEAR | |

- **复权类型 (AuType)**: NONE(不复权)、QFQ(前复权)、HFQ(后复权)
- **最大返回条数**: `max_count` 参数控制，单次请求最大 1000 条，支持分页 (`page_req_key`)
- **时间范围**: start/end 组合支持 str/None，若都为 None 则返回最近 365 天数据
- **返回字段**: code, name, time_key, open, close, high, low, pe_ratio, turnover_rate, volume, turnover, change_rate, last_close
- **美股支持**: `extended_time=True` 可获取盘前盘后数据，`session` 参数控制时段
- **接口限频**: 具体限频规则见各接口页面底部说明
- **历史K线额度**: 每7天内每请求1只股票占用1个额度，同一股票不同周期不重复累计

### 1.2 实时行情订阅

- **接口**: `subscribe(code_list, subtype_list, is_first_push=True, subscribe_push=True, is_detailed_orderbook=False, extended_time=False, session=Session.NONE)`
- **取消订阅**: `unsubscribe(code_list, subtype_list)` / `unsubscribe_all()`
- **查询订阅状态**: `query_subscription()` 返回 total_used, remain, own_used, sub_list

**订阅数据类型 (SubType)**:

| 类型 | 说明 |
|------|------|
| QUOTE | 基础报价 |
| ORDER_BOOK | 摆盘（买卖盘口） |
| TICKER | 逐笔成交 |
| RT_DATA | 分时数据 |
| K_DAY / K_5M / K_15M / K_30M / K_60M / K_1M / K_WEEK / K_MON / K_3M / K_10M / K_120M / K_180M / K_240M / K_QURATER / K_YEAR | 各周期K线推送 |
| BROKER | 经纪队列 |

- **订阅限制**: 每只股票订阅1个类型占用1个额度，取消订阅释放额度
- **自动取消**: 连接关闭后1分钟自动取消订阅
- **权限要求**: 港股需 LV1 及以上权限（BMP 不支持订阅）

**订阅额度（按用户资产等级）**:

| 用户类型 | 订阅额度 | 历史K线额度 |
|---------|---------|------------|
| 总资产 < 1万 HKD（含未开户） | 100 | 100 |
| 总资产 ≥ 1万 HKD | 300 | 300 |
| 总资产 ≥ 50万 HKD，或月交易笔数 > 200，或月交易额 > 200万 HKD | 1000 | 1000 |
| 总资产 ≥ 500万 HKD，或月交易笔数 > 2000，或月交易额 > 2000万 HKD | 2000 | 2000 |

### 1.3 其他行情接口

- **市场快照**: `get_market_snapshot(code_list)` — 每30秒最多60次
  - 返回: 最新价、开盘、最高、最低、昨收、成交量、成交额、换手率、市值、PE、PB、52周高低等
- **实时报价**: `get_stock_quote(code)` — 需先订阅
- **逐笔成交**: `get_rt_ticker(code)` — 需先订阅 TICKER
- **摆盘(盘口)**: `get_order_book(code)` — 需先订阅 ORDER_BOOK
- **分时数据**: `get_rt_data(code)` — 需先订阅 RT_DATA
- **经纪队列**: `get_broker_queue(code)` — 需先订阅 BROKER（港股特有）
- **当前K线**: `get_cur_kline(code, num=100, ktype=KLType.K_DAY)`
- **股票基本信息**: `get_stock_basicinfo(market, stock_type)`
- **交易日历**: `request_trading_days(market, start, end, code)`
- **板块列表**: `get_plate_list(market, plate)` — 支持行业、地域、概念板块
- **板块成分股**: `get_plate_stock(plate_code)`

### 1.4 资金流向与板块数据

- **板块数据**: 支持行业板块、地域板块、概念板块，可获取板块内股票列表
- **快照数据**: 包含委比、量比、振幅等资金流向相关指标
- **财务筛选**: 支持净利润、营收、ROE、EPS 等 50+ 财务指标筛选
- **技术指标筛选**: 支持 MA、EMA、RSI、KDJ、MACD、BOLL 等自定义技术指标组合筛选
- **形态识别**: 支持 MA/EMA 多头空头排列、KDJ/MACD 金叉死叉顶底背离、BOLL 突破等形态筛选

### 1.5 期权数据

- **期权快照**: 通过 `get_market_snapshot` 获取期权数据
  - 行权价、合约数、未平仓合约数、隐含波动率、溢价
  - 希腊值: Delta、Gamma、Vega、Theta、Rho
  - 期权类型: 美式/欧式/百慕大，看涨/看跌
  - 指数期权: 普通/小型
- **期权筛选**: 支持按价内/价外、到期日、行权价等条件筛选窝轮和期权

### 1.6 期货数据

- **期货快照**: 昨结价、持仓量、日增仓、是否主连合约、最后交易时间
- **期货交易**: 支持 CME、CBOT、NYMEX、COMEX 等交易所
- **模拟期货**: 支持美国、香港、新加坡、日本期货模拟

## 2. 交易接口

### 2.1 下单

- **接口**: `place_order(price, qty, code, trd_side, order_type=OrderType.NORMAL, adjust_limit=0, trd_env=TrdEnv.REAL, acc_id=0, remark=None, time_in_force=TimeInForce.DAY, fill_outside_rth=False, aux_price=None, trail_type=None, trail_value=None, trail_spread=None, session=Session.NONE, position_id=NONE)`
- **交易方向 (TrdSide)**: BUY(买入)、SELL(卖出)、SELL_SHORT(卖空，仅日本)、BUY_BACK(买回，仅日本)
- **订单有效期 (TimeInForce)**: DAY(当日有效)、GTC(撤销前有效)、IOC(立即成交或取消)
- **交易环境 (TrdEnv)**: SIMULATE(模拟)、REAL(真实)

**订单类型 (OrderType)**:

| 类型 | 说明 | 适用场景 |
|------|------|---------|
| NORMAL | 限价单 | 通用 |
| MARKET | 市价单 | 通用 |
| ABSOLUTE_LIMIT | 绝对限价订单 | |
| AUCTION | 竞价市价单 | |
| AUCTION_LIMIT | 竞价限价单 | |
| SPECIAL_LIMIT | 特别限价单 | |
| SPECIAL_LIMIT_ALL | 特别限价且要求全部成交 | |
| STOP | 止损市价单 | 止损 |
| STOP_LIMIT | 止损限价单 | 止损 |
| MARKET_IF_TOUCHED | 触及市价单（止盈） | 止盈 |
| LIMIT_IF_TOUCHED | 触及限价单（止盈） | 止盈 |
| TRAILING_STOP | 跟踪止损市价单 | 跟踪止损 |
| TRAILING_STOP_LIMIT | 跟踪止损限价单 | 跟踪止损 |
| TWAP_LIMIT | 时间加权限价算法单 | 算法交易（港股、美股） |
| TWAP | 时间加权市价算法单 | 算法交易（仅美股） |
| VWAP_LIMIT | 成交量加权限价算法单 | 算法交易（港股、美股） |
| VWAP | 成交量加权市价算法单 | 算法交易（仅美股） |

### 2.2 改单/撤单

- **改单接口**: `modify_order(modify_order_op, order_id, qty, price, adjust_limit=0, ...)`
- **操作类型 (ModifyOrderOp)**: NORMAL(修改)、CANCEL(撤单)、DISABLE(使失效)、ENABLE(使生效)、DELETE(删除)
- **全部撤单**: `cancel_all_order(trd_env, acc_id, trdmarket)` — 模拟交易及A股通暂不支持
- **限制**: A股通市场不支持改单，仅支持撤单

### 2.3 账户查询

- **账户信息**: `accinfo_query(trd_env)` — 返回资产净值、现金、购买力、市值、冻结资金等
- **订单查询**: `order_list_query(trd_env)` — 查询当日订单列表
- **历史订单**: `history_order_list_query(trd_env, start, end)` — 查询历史订单
- **成交查询**: `deal_list_query(trd_env)` — 查询当日成交
- **历史成交**: `history_deal_list_query(trd_env, start, end)`
- **最大可买可卖**: `acctradinginfo_query(trd_side, code, price, trd_env)`

### 2.4 持仓查询

- **接口**: `position_list_query(trd_env)`
- **返回字段**: position_id, code, name, qty(持有数量), can_sell_qty(可卖数量), cost_price(成本价), val(市值), pl_val(盈亏), pl_ratio(盈亏比), 今日买卖统计等

### 2.5 支持的交易市场 (TrdMarket)

| 市场 | 代码 | 说明 |
|------|------|------|
| 港股 | HK | |
| 美股 | US | |
| A股 | CN | 通过沪/深股通 |
| A股通 | HKCC | |
| 期货 | FUTURES | |
| 新加坡 | SG | |
| 日本 | JP | |
| 澳大利亚 | AU | |
| 马来西亚 | MY | |
| 加拿大 | CA | |
| 加密货币 | CRYPTO | |

### 2.6 订单状态 (OrderStatus)

WAITING_SUBMIT → SUBMITTING → SUBMITTED → FILLED_PART / FILLED_ALL / CANCELLED_PART / CANCELLED_ALL / FAILED / DISABLED / DELETED

## 3. 技术限制汇总表

| 资源 | 限制 | 说明 |
|------|------|------|
| 行情接口限频 | 各接口不同 | 如快照: 30秒内最多60次 |
| 订阅额度(最低) | 100 | 总资产 < 1万 HKD |
| 订阅额度(标准) | 300 | 总资产 ≥ 1万 HKD |
| 订阅额度(高级) | 1000 | 总资产 ≥ 50万 HKD 或达标交易量 |
| 订阅额度(顶级) | 2000 | 总资产 ≥ 500万 HKD 或达标交易量 |
| 历史K线额度(最低) | 100/7天 | 总资产 < 1万 HKD |
| 历史K线额度(标准) | 300/7天 | 总资产 ≥ 1万 HKD |
| 历史K线额度(高级) | 1000/7天 | 总资产 ≥ 50万 HKD 或达标交易量 |
| 历史K线额度(顶级) | 2000/7天 | 总资产 ≥ 500万 HKD 或达标交易量 |
| 单次K线请求 | max_count=1000 | 支持分页获取更多 |
| 快照接口限频 | 60次/30秒 | 匀速 0.5秒/次或突发模式 |
| 连接数 | 有限制 | 需及时 close() 释放连接 |
| 模拟交易订单类型 | 仅限价单和市价单 | 不支持条件单等高级类型 |
| A股通改单 | 不支持 | 仅支持撤单 |

## 4. SDK 特性

### 4.1 Python SDK

- **包名**: `futu-api`
- **最新版本**: 10.5.6508（与 API 文档版本同步）
- **安装**: `pip install futu-api`
- **Python 版本**: 支持 Python 2.7 / Python 3.x
- **依赖**: protobuf, pandas, pyzmq 等（见 requirements.txt）
- **协议**: 基于 Protobuf 的 TCP 通信，支持 WebSocket

### 4.2 异步支持

- **同步模式**: 默认同步调用，API 调用阻塞等待返回
- **异步数据接收**: `quote_ctx.start()` 开启异步数据接收线程
- **回调机制**: 通过 `set_handler()` 设置回调对象处理实时推送
  - `OrderBookHandlerBase` — 摆盘回调
  - `TickerHandlerBase` — 逐笔回调
  - `QuoteHandlerBase` — 报价回调
  - `KLineHandlerBase` — K线回调
  - `TradeOrderHandlerBase` — 订单状态推送
  - `DealHandlerBase` — 成交推送

### 4.3 错误码体系

- **返回格式**: `(ret_code, data)` 元组
- **RET_OK**: 成功
- **RET_ERROR**: 失败，data 中包含错误描述字符串
- **错误类型**: 参数错误、网络错误、权限不足、限频超限、订阅额度不足等

### 4.4 OpenD 部署要求

- **支持系统**: Windows、MacOS、CentOS、Ubuntu
- **配置文件**: FutuOpenD.xml（启动参数）、Appdata.dat（程序数据）
- **核心配置**:
  - `ip`: 监听地址（默认 127.0.0.1）
  - `api_port`: API 端口（默认 11111）
  - `login_account` / `login_pwd`: 登录账号密码
  - `qot_push_frequency`: 推送频率控制
  - `websocket_ip` / `websocket_port`: WebSocket 服务
- **安全**: 非本地监听时需配置 RSA 私钥（交易接口）
- **远程操作**: 支持 telnet 远程管理

### 4.5 架构说明

```
Python SDK (futu-api) ←→ OpenD 网关 (FutuOpenD) ←→ 富途服务器
         ↕                        ↕
   本地TCP/WebSocket          本地配置/日志
```

- Python SDK 通过 TCP/WebSocket 连接本地 OpenD
- OpenD 负责与富途服务器通信、维护登录状态、缓存数据
- 一个 OpenD 可服务多个 SDK 连接

## 5. 与其他券商API对比

| 特性 | Futu OpenAPI | IB (盈透) API | Tiger (老虎) Open API |
|------|-------------|---------------|---------------------|
| **Python SDK** | futu-api (官方) | ib_insync / ibapi | tigeropen |
| **网关程序** | OpenD (必须) | TWS / Gateway | 无 (直连REST) |
| **通信协议** | Protobuf over TCP | 自有二进制协议 | REST + WebSocket |
| **异步支持** | 回调模式 + start/stop | 原生异步 | 异步 |
| **历史K线周期** | 16种 (1min~year) | 多种 (1s~month) | 多种 (1min~month) |
| **历史K线额度** | 100~2000/7天 (按资产) | 无硬性限制 | 有调用频率限制 |
| **订阅额度** | 100~2000 (按资产) | 约100 (可申请增加) | 有频率限制 |
| **支持市场** | 港/美/A/新/日/澳/马/加/加密货币 | 全球150+市场 | 港/美/A/澳/新 |
| **订单类型** | 限价/市价/止损/止盈/跟踪止损/算法单 | 非常丰富 (50+) | 限价/市价/止损/止盈 |
| **算法单** | TWAP / VWAP | 丰富 (算法交易库) | 有限 |
| **期权数据** | 希腊值、隐含波动率 | 完整期权链 | 希腊值 |
| **期货支持** | CME/CBOT/NYMEX/COMEX | 全球期货 | 有限 |
| **模拟交易** | 支持 (股票/期权/期货) | 支持 (Paper Trading) | 支持 |
| **条件单** | 止损/止盈/跟踪止损 | 丰富条件单 | 基本条件单 |
| **费率** | 免费 (需行情权限) | 免费 (需开户) | 免费 (需开户) |
| **中文文档** | 完善 | 英文为主 | 有中文 |
| **社区活跃度** | GitHub 开源 | 大型社区 | GitHub 开源 |
| **部署难度** | 需运行 OpenD | 需运行 TWS/Gateway | 较简单 |

### 5.1 Futu API 优势
- 中文文档完善，上手门槛低
- 港股行情数据优质（免费 LV2）
- 支持 A 股通交易
- 加密货币行情和交易支持
- 技术指标和形态筛选能力（内置）
- 模拟交易完善（股票/期权/期货）

### 5.2 Futu API 劣势
- 历史K线额度有限制（按资产等级）
- 需要运行 OpenD 网关程序
- 全球市场覆盖不如 IB 广泛
- 算法单种类不如 IB 丰富
- 条件单功能相对基础

## 6. 快速上手示例

```python
from futu import *

# 行情上下文
quote_ctx = OpenQuoteContext(host='127.0.0.1', port=11111)

# 获取历史K线
ret, data, page_req_key = quote_ctx.request_history_kline(
    'HK.00700', 
    start='2024-01-01', 
    end='2024-12-31',
    ktype=KLType.K_DAY,
    max_count=1000
)

# 订阅实时行情
quote_ctx.subscribe(['HK.00700'], [SubType.QUOTE, SubType.ORDER_BOOK])
ret, data = quote_ctx.get_stock_quote(['HK.00700'])

quote_ctx.close()

# 交易上下文
trd_ctx = OpenSecTradeContext(
    filter_trdmarket=TrdMarket.HK, 
    host='127.0.0.1', 
    port=11111,
    security_firm=SecurityFirm.FUTUSECURITIES
)

# 解锁交易
trd_ctx.unlock_trade('your_password')

# 下单
ret, data = trd_ctx.place_order(
    price=400.0, 
    qty=100, 
    code='HK.00700', 
    trd_side=TrdSide.BUY, 
    order_type=OrderType.NORMAL,
    trd_env=TrdEnv.REAL
)

# 查询持仓
ret, data = trd_ctx.position_list_query(trd_env=TrdEnv.REAL)

trd_ctx.close()
```

## 7. 参考链接

- [Futu API 官方文档](https://openapi.futunn.com/futu-api-doc/)
- [Python SDK GitHub](https://github.com/FutunnOpen/py-futu-api)
- [PyPI futu-api](https://pypi.org/project/futu-api/)
- [权限与额度说明](https://openapi.futunn.com/futu-api-doc/intro/authority.html)
- [OpenD 下载](https://support.futunn.com/topic464)
