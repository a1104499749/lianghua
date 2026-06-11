#!/usr/bin/env python3
"""
启动入口
- 初始化策略注册中心
- 启动 Web 服务
"""
import logging
import sys
import os

# 确保 backend/ 在 path 中，使 config / core / strategies 等包可以被直接 import
_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(_ROOT, "backend"))

from config import WEB_HOST, WEB_PORT


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    )
    logger = logging.getLogger("lianghua")

    # 1. 初始化策略注册中心
    from strategies.registry import registry
    registry.auto_discover()
    logger.info(f"策略注册中心: {registry}")

    # 2. 初始化 Flask 应用（包括依赖注入）
    from web.app import app, create_app
    create_app()

    # 3. 启动 Web 服务
    logger.info(f"启动 Web 服务: http://{WEB_HOST}:{WEB_PORT}")
    app.run(host=WEB_HOST, port=WEB_PORT, debug=False, use_reloader=False)


if __name__ == "__main__":
    main()
