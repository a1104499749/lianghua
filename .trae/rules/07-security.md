---
alwaysApply: true
---

# 安全规范

本规则 alwaysApply，因为安全问题可能出现在任何文件中。

## 输入验证

- API 路由必须校验必要参数（非空、类型、范围）
- 使用 FastAPI 的类型注解 + Query/Path/Body 自动验证
- 复杂验证用 Pydantic v2 模型
- 股票代码格式校验: 必须以 `SH.`/`SZ.`/`HK.` 等前缀开头
- 日期范围校验: `start <= end`，不超过合理范围

## SQL 安全

- 所有 SQL 查询使用 `?` 参数化占位符
- 禁止 f-string / 字符串拼接 / `.format()` 构造 SQL
- 业务代码禁止 `import sqlite3`（通过 Repository Protocol 访问）
- infrastructure 层的 SQLite 操作必须使用参数化查询

```python
# 正确
cursor.execute("SELECT * FROM kline WHERE code = ? AND period = ?", (code, period))

# 禁止
cursor.execute(f"SELECT * FROM kline WHERE code = '{code}'")
```

## 依赖安全

- 不引入 `requirements.txt` 之外的依赖
- 新增依赖必须评审（功能是否必需、维护状态、安全历史）
- 定期 `pip-audit` 检查已知漏洞

## 外部服务隔离

- futu-api 调用必须通过 `FutuMarketDataRepository`
- 禁止业务代码 `import futu`
- 禁止 domain/application 层 `import futu`
- 外部服务错误必须捕获并转换为 `ApiErrorCode.FUTU_API_ERROR`

## 数据库文件安全

- SQLite/DuckDB 文件路径从 config 获取，不硬编码
- `data/` 目录下的 `.db` 文件已在 `.gitignore` 中
- 连接管理: 必须使用 `try/finally` 或 `with` 语句确保连接关闭

## WebSocket 安全

- WS 消息必须验证 `type` 字段
- 广播数据不包含敏感信息（密码、密钥）
- 连接断开必须清理资源

## 安全严禁清单

- 引用 [00-project-overview.md](./00-project-overview.md) 全局严禁清单
- `import sqlite3` 在 domain 层
- `import futu` 在 domain/application 层
- 硬编码密码/密钥/token
- f-string 构造 SQL
- 日志中记录完整连接信息（host:port）
- 在 `.env` 之外的文件存储密钥
