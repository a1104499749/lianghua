"""
数据基础设施层（Data Infrastructure Layer）

设计哲学：数据是量化系统的一等公民，不是各领域的附属品。

本层职责：
1. 实现 Domain Layer 定义的 Repository Protocol（依赖倒置）
2. 管理数据资产的依赖关系与调度（DAG 引擎）
3. 保障数据质量（质量引擎）
4. 统一缓存管理（缓存管理器）
5. 追踪数据血缘（血缘追踪器）
6. 管理数据版本（版本管理器）
7. 提供数据可观测性（可观测中心）

边界约束（符合 .trae/rules/00-project-overview.md）：
- ❌ 不包含业务规则（因子计算逻辑、信号生成规则、风控策略、撮合算法留在领域层）
- ❌ 不 import sqlite3 / futu（通过 infrastructure 层访问）
- ✅ 复用 event_bus/bus.py 发布数据事件
- ✅ 所有接口使用 Protocol（无 I 前缀）
"""
from __future__ import annotations
