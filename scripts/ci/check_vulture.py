"""
Vulture 死代码检测 CI 脚本（v2.7 DDD）

依据：docs/API架构升级/后端DDD重构迁移计划-v2.md §6.4
用途：CI 防回退，检测未使用的代码（unused imports / unused variables）

策略：
1. 跑 vulture --min-confidence 80
2. 已知误报通过正则过滤（策略接口 **kw / Protocol 签名参数）
3. 真实死代码 → 退出码 1，CI fail

用法：
    python scripts/ci/check_vulture.py
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path


# 已知误报模式（正则）— 这些是合理的接口签名/类型注解，非死代码
IGNORE_PATTERNS = [
    # 策略接口 **kw：基类签名有 holding_days/market_data，子类用 **kw 吸收扩展参数
    r"unused variable 'kw'",
    # __exit__ 协议签名：exc_type/exc_val/exc_tb 三参数必须保留
    r"unused variable 'exc_tb'",
    r"unused variable 'exc_val'",
    # 通知接口签名：单租户场景 user_id 未使用，但接口签名保留
    r"unused variable 'user_id'",
]

# 已知误报的导入（类型注解用，运行时未直接调用）
IGNORE_IMPORTS = [
    "BacktestRepository",  # Protocol 类型注解
    "Set",                 # event_bus 类型注解
    "UnitOfWork",          # Protocol 类型注解
    "SQLiteUnitOfWork",    # Protocol 类型注解
]


def is_ignored(line: str) -> bool:
    """判断是否为已知误报"""
    # 检查导入误报
    if any(f"unused import '{imp}'" in line for imp in IGNORE_IMPORTS):
        return True
    # 检查模式误报
    for pattern in IGNORE_PATTERNS:
        if re.search(pattern, line):
            return True
    return False


def main() -> int:
    project_root = Path(__file__).resolve().parent.parent.parent
    backend_dir = project_root / "backend"

    if not backend_dir.exists():
        print(f"[FAIL] backend/ 目录不存在: {backend_dir}")
        return 1

    cmd = [
        sys.executable, "-m", "vulture",
        str(backend_dir),
        "--min-confidence", "80",
    ]

    print(f"[INFO] 跑 vulture: {' '.join(cmd)}")
    result = subprocess.run(cmd, capture_output=True, text=True, cwd=str(project_root))

    # 过滤掉已知误报
    output_lines = []
    for line in result.stdout.splitlines():
        if not is_ignored(line):
            output_lines.append(line)

    filtered_output = "\n".join(output_lines).strip()

    if filtered_output:
        print("[FAIL] 发现死代码（unused code）:")
        print(filtered_output)
        print("\n[提示] 若为合理误报，请在 scripts/ci/check_vulture.py 的 IGNORE_PATTERNS/IGNORE_IMPORTS 中登记")
        return 1

    print("[PASS] vulture 检测通过，无死代码")
    return 0


if __name__ == "__main__":
    sys.exit(main())
