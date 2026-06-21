"""市场数据基础设施（v3.6 DDD infrastructure/market_data/）

公开 API（v3.6 严格 DDD 重构）：
- 仓储：
  - SQLiteMarketDataRepository：SQLite 持久化仓储
  - InMemoryMarketDataRepository：内存仓储（测试用）
  - FutuMarketDataRepository：futu-api 仓储（带去重/额度/锁守卫）
- 客户端：
  - FutuClient：futu-api SDK 薄壳（连接管理 + 数据转换）
- 业务级独立组件（futu-api 调用守护）：
  - FutuRateLimiter：30s/60次令牌桶限流
  - OpendState：OpenD TCP 可用性状态（5s 缓存）
  - check_opend_tcp：TCP 连接测试（OpenD 11111 端口）
  - FutuDedup：5 分钟去重（避免同 (code, kline_type) 重复调用）
  - FutuQuotaGuard：历史 K 线额度守卫（官方要求）

设计原则：
- 单一职责：每个组件一个职责
- composition over inheritance：仓储通过 composition 持有组件
- 公开 API 完整：所有需要的类型都在 __all__ 中
"""
from .futu_client import FutuClient
from .futu_dedup import FutuDedup
from .futu_opend_state import OpendState, check_opend_tcp
from .futu_quota import FutuQuotaGuard
from .futu_rate_limiter import FutuRateLimiter
from .futu_repository import FutuMarketDataRepository
from .repositories import InMemoryMarketDataRepository, SQLiteMarketDataRepository

__all__ = [
    # 仓储
    "SQLiteMarketDataRepository",
    "InMemoryMarketDataRepository",
    "FutuMarketDataRepository",
    # 客户端
    "FutuClient",
    # 业务级独立组件
    "FutuRateLimiter",
    "OpendState",
    "check_opend_tcp",
    "FutuDedup",
    "FutuQuotaGuard",
]
