"""
presentation 入口（v2.7 DDD）

负责 FastAPI 应用初始化、生命周期管理、路由注册。
所有依赖通过 application services 注入，禁 set_xxx_deps 模式。
"""
from .main import app, create_app

__all__ = ["app", "create_app"]
