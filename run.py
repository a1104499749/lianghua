#!/usr/bin/env python3
"""
启动入口
- 初始化策略注册中心
- 启动 Web 服务
"""
import logging
import sys
import os

# 确保项目根目录在 path 中
sys.path.insert(0, os.path.dirname(__file__))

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

    # 2. 启动 Web 服务
    from web.app import app
    logger.info(f"启动 Web 服务: http://{WEB_HOST}:{WEB_PORT}")
    app.run(host=WEB_HOST, port=WEB_PORT, debug=True)


if __name__ == "__main__":
    main()
