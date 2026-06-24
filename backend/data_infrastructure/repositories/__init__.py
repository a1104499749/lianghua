"""Repository 实现（领域层接口的实现）。

数据基础设施层实现 Domain Layer 定义的 Repository Protocol。
迁移策略：通过依赖注入切换，领域层代码零改动。
"""
from __future__ import annotations
