"""
presentation/dependencies/ —— FastAPI 依赖注入实现（v3.0 重构版）

将原本集中在大而全的 deps.py 中的职责拆分为：
- registry.py: 统一依赖注册表
- repository_factory.py: 仓储工厂
- service_providers.py: 应用服务提供者
- config.py: 路径与初始化配置
- utils.py: 通用工具函数

对外接口仍通过 presentation.deps 统一暴露，保持向后兼容。
"""
