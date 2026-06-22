---
name: futu-realtime-push-test
description: "开盘前全栈验证富途实时订阅链路。Invoke when user asks to test Futu realtime subscription before market open or to verify push/K-line aggregation end-to-end."
---

# 富途实时订阅开盘前全栈验证技能

## 用途

在开盘前（或任何需要验证实时订阅的时刻），一键检查后端的 OpenD 连接、订阅额度、实时推送、WebSocket 广播、tick → K 线聚合是否全部正常工作。

## 触发条件

- 用户说"开盘前测试一下富途实时订阅"
- 用户说"验证实时推送链路"
- 用户说"futu 实时订阅全栈测试"
- 每次修改 realtime/ handlers/sink/subscriber 后需要回归验证

## 执行步骤

1. 读取 `.env` 确认 `REALTIME_ENABLED=true`。
2. 启动后端（如果未运行）。
3. 调用脚本 `.trae/skills/futu-realtime-push-test/scripts/smoke_test.py`。
4. 脚本输出检查清单与结果。

## 脚本行为

脚本会按顺序检查：

1. **配置检查**：`REALTIME_ENABLED` 是否为 `true`。
2. **OpenD 连接**：调用 `GET /api/v1/market-data/realtime/subscription`，确认 `connected=true`。
3. **订阅一只股票**：调用 `POST /api/v1/market-data/realtime/subscribe`，订阅 `HK.00700` 的 `QUOTE`。
4. **等待推送**：最多等待 10 秒，轮询 `GET /api/v1/market-data/realtime/ticks?code=HK.00700`。
5. **检查实时 K 线聚合**：调用 `GET /api/v1/market-data/realtime/kline/HK.00700/K_1M`。
6. **反订阅**：调用 `POST /api/v1/market-data/realtime/unsubscribe`。
7. **输出结果**：PASS/FAIL 清单。

## 使用方式

```bash
python .trae/skills/futu-realtime-push-test/scripts/smoke_test.py
```

## 环境要求

- 后端已启动且可访问 `http://127.0.0.1:8000`
- OpenD 已登录并运行
- `.env` 中 `REALTIME_ENABLED=true`
