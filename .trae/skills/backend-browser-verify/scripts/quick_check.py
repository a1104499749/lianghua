#!/usr/bin/env python3
"""
后端浏览器验证 - 快速检测脚本

在调用 browser_use 子代理之前，先用此脚本快速检测后端是否启动、
基础 API 是否正常。如果快速检测失败，则无需进入浏览器验证。

用法:
    python .trae/skills/backend-browser-verify/scripts/quick_check.py
    python .trae/skills/backend-browser-verify/scripts/quick_check.py --base-url http://127.0.0.1:5023
    python .trae/skills/backend-browser-verify/scripts/quick_check.py --json
"""

import json
import sys
import time
import urllib.request
import urllib.error
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class CheckResult:
    name: str
    passed: bool
    message: str
    duration_ms: float = 0.0
    details: dict = field(default_factory=dict)


@dataclass
class VerifyResult:
    overall_passed: bool
    checks: List[CheckResult]
    total_duration_ms: float
    swagger_url: str
    health_url: str
    openapi_url: str


def http_get(url: str, timeout: float = 5.0) -> tuple[int, dict, float]:
    """发送 HTTP GET 请求，返回 (status_code, response_json, duration_ms)"""
    start = time.time()
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8")
            duration = (time.time() - start) * 1000
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                data = {"raw": body[:200]}
            return resp.status, data, duration
    except urllib.error.HTTPError as e:
        duration = (time.time() - start) * 1000
        try:
            body = e.read().decode("utf-8")
            data = json.loads(body)
        except Exception:
            data = {"error": str(e)}
        return e.code, data, duration
    except Exception as e:
        duration = (time.time() - start) * 1000
        return 0, {"error": str(e)}, duration


def run_checks(base_url: str) -> VerifyResult:
    """执行所有快速检查"""
    checks: List[CheckResult] = []
    total_start = time.time()

    # 1. 健康检查
    health_url = f"{base_url}/api/v1/meta/health"
    status, data, duration = http_get(health_url)
    passed = status == 200 and isinstance(data, dict) and data.get("code") == 0
    checks.append(CheckResult(
        name="健康检查 /meta/health",
        passed=passed,
        message=f"HTTP {status}, code={data.get('code', 'N/A')}, status={data.get('data', {}).get('status', 'N/A') if isinstance(data.get('data'), dict) else 'N/A'}" if passed else f"失败: HTTP {status}",
        duration_ms=duration,
        details=data if isinstance(data, dict) else {},
    ))

    # 2. 系统信息
    info_url = f"{base_url}/api/v1/meta/info"
    status, data, duration = http_get(info_url)
    passed = status == 200 and isinstance(data, dict) and data.get("code") == 0
    checks.append(CheckResult(
        name="系统信息 /meta/info",
        passed=passed,
        message=f"HTTP {status}, version={data.get('data', {}).get('version', 'N/A') if isinstance(data.get('data'), dict) else 'N/A'}" if passed else f"失败: HTTP {status}",
        duration_ms=duration,
    ))

    # 3. Swagger UI 可访问性
    swagger_url = f"{base_url}/docs"
    status, data, duration = http_get(swagger_url)
    # Swagger 返回 HTML，不是 JSON
    passed = status == 200
    checks.append(CheckResult(
        name="Swagger UI /docs",
        passed=passed,
        message=f"HTTP {status}" if passed else f"失败: HTTP {status}",
        duration_ms=duration,
    ))

    # 4. OpenAPI JSON
    openapi_url = f"{base_url}/openapi.json"
    status, data, duration = http_get(openapi_url)
    passed = status == 200 and isinstance(data, dict) and "paths" in data
    path_count = len(data.get("paths", {})) if isinstance(data, dict) else 0
    checks.append(CheckResult(
        name="OpenAPI Schema /openapi.json",
        passed=passed,
        message=f"HTTP {status}, {path_count} 个端点" if passed else f"失败: HTTP {status}",
        duration_ms=duration,
        details={"path_count": path_count} if passed else {},
    ))

    # 5. 因子列表（验证领域路由注册）
    factors_url = f"{base_url}/api/v1/factors/list"
    status, data, duration = http_get(factors_url)
    passed = status == 200 and isinstance(data, dict) and data.get("code") == 0
    checks.append(CheckResult(
        name="因子列表 /factors/list",
        passed=passed,
        message=f"HTTP {status}, code={data.get('code', 'N/A')}" if passed else f"失败: HTTP {status}",
        duration_ms=duration,
    ))

    # 6. 404 错误格式验证
    notfound_url = f"{base_url}/api/v1/nonexistent/path"
    status, data, duration = http_get(notfound_url)
    passed = status == 404 and isinstance(data, dict) and "code" in data and "message" in data
    checks.append(CheckResult(
        name="404 错误格式",
        passed=passed,
        message=f"HTTP {status}, 统一响应格式正常" if passed else f"失败: 格式不符合预期",
        duration_ms=duration,
    ))

    total_duration = (time.time() - total_start) * 1000
    overall_passed = all(c.passed for c in checks)

    return VerifyResult(
        overall_passed=overall_passed,
        checks=checks,
        total_duration_ms=total_duration,
        swagger_url=swagger_url,
        health_url=health_url,
        openapi_url=openapi_url,
    )


def print_console(result: VerifyResult, base_url: str) -> None:
    """以控制台友好的方式输出结果"""
    width = 60
    print()
    print("=" * width)
    print("  后端浏览器验证 - 快速检测报告")
    print("=" * width)
    print(f"  目标地址: {base_url}")
    print(f"  总耗时:   {result.total_duration_ms:.1f} ms")
    print("-" * width)

    for i, check in enumerate(result.checks, 1):
        status_icon = "✅" if check.passed else "❌"
        print(f"  [{i}/{len(result.checks)}] {status_icon} {check.name}")
        print(f"         {check.message} ({check.duration_ms:.1f} ms)")

    print("-" * width)

    if result.overall_passed:
        print("  🟢 全部通过！可以进入浏览器完整验证")
        print()
        print("  下一步:")
        print("  - 打开 Swagger UI: " + result.swagger_url)
        print("  - 或使用 browser_use 子代理执行完整验证")
    else:
        failed = [c for c in result.checks if not c.passed]
        print(f"  🔴 {len(failed)}/{len(result.checks)} 项未通过")
        print()
        print("  排查建议:")
        print("  1. 确认后端是否启动: python start.py --dev")
        print("  2. 确认端口是否正确: 默认 5023")
        print("  3. 查看后端日志排查错误")

    print("=" * width)
    print()


def print_json(result: VerifyResult, base_url: str) -> None:
    """以 JSON 格式输出结果"""
    output = {
        "base_url": base_url,
        "overall_passed": result.overall_passed,
        "total_duration_ms": round(result.total_duration_ms, 2),
        "swagger_url": result.swagger_url,
        "health_url": result.health_url,
        "openapi_url": result.openapi_url,
        "checks": [
            {
                "name": c.name,
                "passed": c.passed,
                "message": c.message,
                "duration_ms": round(c.duration_ms, 2),
                "details": c.details,
            }
            for c in result.checks
        ],
    }
    print(json.dumps(output, ensure_ascii=False, indent=2))


def main():
    import argparse

    parser = argparse.ArgumentParser(description="后端浏览器验证 - 快速检测脚本")
    parser.add_argument(
        "--base-url",
        default="http://127.0.0.1:5023",
        help="后端基础 URL（默认: http://127.0.0.1:5023）",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="以 JSON 格式输出",
    )
    args = parser.parse_args()

    result = run_checks(args.base_url)

    if args.json:
        print_json(result, args.base_url)
    else:
        print_console(result, args.base_url)

    sys.exit(0 if result.overall_passed else 1)


if __name__ == "__main__":
    main()
