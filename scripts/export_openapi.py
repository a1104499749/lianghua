"""
FastAPI OpenAPI 规范导出工具

将 backend/presentation/main.py 的 OpenAPI 规范导出为 JSON 文件，
供前端 orval 自动生成 TypeScript 类型 + React Query Hooks。

用法:
    cd i:/Project/lianghua
    python scripts/export_openapi.py [output_path]

默认输出: frontend/openapi-spec.json
"""
import json
import os
import sys
from pathlib import Path

# 设置 sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = PROJECT_ROOT / "backend"
for p in (str(PROJECT_ROOT), str(BACKEND_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)


def export(output_path: str = None):
    """导出 OpenAPI 规范到 JSON 文件"""
    if output_path is None:
        # 默认输出到前端项目根（v2 DDD + V3 视觉栈：前端从 backend/web/frontend 迁出到 frontend/）
        output_path = str(PROJECT_ROOT / "frontend" / "openapi-spec.json")
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    # 动态导入避免提前执行 lifespan
    from presentation.main import app

    schema = app.openapi()

    # 写入文件
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(schema, f, ensure_ascii=False, indent=2)

    # 统计
    paths = schema.get("paths", {})
    total_endpoints = sum(
        len([m for m in ops if m in ("get", "post", "put", "delete", "patch")])
        for ops in paths.values()
    )

    print("=" * 60)
    print("OpenAPI 规范已导出")
    print("=" * 60)
    print(f"  路径:     {output_path}")
    print(f"  OpenAPI:  {schema.get('openapi', '?')}")
    print(f"  Title:    {schema.get('info', {}).get('title', '?')}")
    print(f"  Version:  {schema.get('info', {}).get('version', '?')}")
    print(f"  路径数:   {len(paths)}")
    print(f"  端点数:   {total_endpoints}")
    print(f"  Schemas:  {len(schema.get('components', {}).get('schemas', {}))}")
    print("=" * 60)
    return output_path


if __name__ == "__main__":
    output = sys.argv[1] if len(sys.argv) > 1 else None
    export(output)
