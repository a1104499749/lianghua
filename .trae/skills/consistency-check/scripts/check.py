#!/usr/bin/env python3
"""consistency-check: 前后端类型一致性扫描。

Usage: python check.py [--root <project_root>] [--json]
Exit:  0 = CONSISTENT, 1 = 有 INCONSISTENT
Stdlib only, zero dependency.

检查 4 类:
  A. 枚举值一致性(KLineType / AdjustType / ReportType / AnomalyType)
  B. 错误码一致性(ApiErrorCode 前后端比对)
  C. API 路径一致性(后端 @router.* 装饰器 vs 前端 orval generated)
  D. WebSocket 通道一致性(后端 broadcast_channel vs 前端 message type)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

GREEN = "\033[32m"
RED = "\033[31m"
YELLOW = "\033[33m"
RESET = "\033[0m"


# ===== A. 枚举值 =====

# 关键枚举的源/目标文件路径
ENUM_CHECKS: list[dict] = [
    {
        "name": "KLineType",
        "fe_type_name": "KLinePeriod",
        "backend": "backend/domains/market_data/entities.py",
        "frontend": "frontend/src/domains/market-data/types/KLinePeriod.ts",
    },
    {
        "name": "AdjustType",
        "fe_type_name": "AdjustType",
        "backend": "backend/domains/market_data/entities.py",
        "frontend": "frontend/src/domains/market-data/types/index.ts",
    },
    {
        "name": "ReportType",
        "fe_type_name": "ReportType",
        "backend": "backend/domains/report/entities.py",
        "frontend": "frontend/src/domains/report/types/index.ts",
    },
    {
        "name": "AnomalyType",
        "fe_type_name": "AnomalyType",
        "backend": "backend/domains/alert/entities.py",
        "frontend": "frontend/src/domains/monitor/types/index.ts",
    },
]


def extract_python_enum_values(txt: str, enum_name: str) -> set[str]:
    """从 Python 源码提取 Enum 的所有成员值(字符串 Enum)。"""
    pattern = rf"class\s+{enum_name}\s*\([^)]*Enum[^)]*\)\s*:.*?(?=\nclass\s+|\Z)"
    m = re.search(pattern, txt, re.DOTALL)
    if not m:
        return set()
    block = m.group(0)
    # 匹配 NAME = "value" 或 NAME = 'value' 或 NAME = value
    vals = re.findall(r"^\s*[A-Z_][A-Z0-9_]*\s*=\s*['\"]?([A-Za-z0-9_]+)['\"]?", block, re.MULTILINE)
    return {v for v in vals if v.isupper() or v.islower()}


def extract_ts_union_values(txt: str, type_name: str) -> set[str]:
    """从 TS 联合类型提取字符串字面量。"""
    # 匹配: export type KLinePeriod = 'K_1M' | 'K_5M' | ...
    pattern = rf"(?:export\s+)?type\s+{type_name}\s*=\s*([^;]+);"
    m = re.search(pattern, txt)
    if not m:
        return set()
    body = m.group(1)
    # 提取所有 'VALUE'
    return set(re.findall(r"'([A-Za-z0-9_]+)'", body))


def check_enums(root: Path) -> tuple[bool, list[dict]]:
    results = []
    consistent = True
    for c in ENUM_CHECKS:
        be_path = root / c["backend"]
        fe_path = root / c["frontend"]
        if not be_path.exists():
            results.append({"enum": c["name"], "status": "SKIP", "reason": f"backend {c['backend']} 缺失"})
            continue
        if not fe_path.exists():
            results.append({"enum": c["name"], "status": "SKIP", "reason": f"frontend {c['frontend']} 缺失"})
            continue
        try:
            be_txt = be_path.read_text(encoding="utf-8", errors="ignore")
            fe_txt = fe_path.read_text(encoding="utf-8", errors="ignore")
        except OSError as e:
            results.append({"enum": c["name"], "status": "ERROR", "reason": str(e)})
            continue
        be_vals = extract_python_enum_values(be_txt, c["name"])
        fe_vals = extract_ts_union_values(fe_txt, c["fe_type_name"])
        if not be_vals or not fe_vals:
            results.append({"enum": c["name"], "status": "WARN",
                            "reason": f"无法提取: backend={len(be_vals)} frontend={len(fe_vals)}"})
            continue
        missing_in_fe = be_vals - fe_vals
        extra_in_fe = fe_vals - be_vals
        if missing_in_fe or extra_in_fe:
            consistent = False
            results.append({
                "enum": c["name"],
                "status": "INCONSISTENT",
                "missing_in_frontend": sorted(missing_in_fe),
                "extra_in_frontend": sorted(extra_in_fe),
            })
        else:
            results.append({"enum": c["name"], "status": "OK", "count": len(be_vals)})
    return consistent, results


# ===== B. 错误码 =====

def check_error_codes(root: Path) -> tuple[bool, list[dict]]:
    be_path = root / "backend" / "presentation" / "api" / "v1" / "api_utils.py"
    fe_path = root / "frontend" / "shared" / "types" / "errorCodes.ts"
    if not be_path.exists() or not fe_path.exists():
        return True, [{"status": "SKIP", "reason": "ApiErrorCode 文件缺失"}]
    try:
        be_txt = be_path.read_text(encoding="utf-8", errors="ignore")
        fe_txt = fe_path.read_text(encoding="utf-8", errors="ignore")
    except OSError as e:
        return True, [{"status": "ERROR", "reason": str(e)}]

    # 后端: NAME = 6003
    be_codes = dict(re.findall(r"^\s*([A-Z_][A-Z0-9_]*)\s*=\s*(\d+)", be_txt, re.MULTILINE))
    # 前端: NAME = 6003,
    fe_codes = dict(re.findall(r"^\s*([A-Z_][A-Z0-9_]*)\s*=\s*(\d+),", fe_txt, re.MULTILINE))

    common = set(be_codes) & set(fe_codes)
    only_be = set(be_codes) - set(fe_codes)
    only_fe = set(fe_codes) - set(be_codes)
    value_mismatch = [
        {"name": n, "backend": be_codes[n], "frontend": fe_codes[n]}
        for n in common if be_codes[n] != fe_codes[n]
    ]

    consistent = not (only_be or only_fe or value_mismatch)
    detail = {
        "status": "OK" if consistent else "INCONSISTENT",
        "backend_total": len(be_codes),
        "frontend_total": len(fe_codes),
        "only_in_backend": sorted(only_be),
        "only_in_frontend": sorted(only_fe),
        "value_mismatch": value_mismatch,
    }
    return consistent, [detail]


# ===== C. API 路径 =====

def check_api_paths(root: Path) -> tuple[bool, list[dict]]:
    be_dir = root / "backend" / "presentation" / "api" / "v1"
    fe_orval = root / "frontend" / "src" / "infrastructure" / "api" / "generated" / "lianghuaQuantAPI.ts"
    if not be_dir.exists():
        return True, [{"status": "SKIP", "reason": "后端 api/v1/ 目录缺失"}]

    # 后端: 拼接 prefix + @router 路径
    #   router = APIRouter(prefix="/market-data")
    #   @router.get("/kline")  -> 完整路径: /market-data/kline
    # 顶层 api_v1 也有 prefix="/api/v1"
    be_paths: set[str] = set()
    for p in be_dir.rglob("*.py"):
        if p.name.startswith("_"):
            continue
        try:
            txt = p.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        # 抽取本文件 router 声明的 prefix
        prefix_m = re.search(r'APIRouter\s*\(\s*prefix\s*=\s*["\']([^"\']+)["\']', txt)
        local_prefix = prefix_m.group(1) if prefix_m else ""
        # 抽取 @router.X 路径
        for m in re.finditer(r'@router\.\w+\(\s*["\']([^"\']+)["\']', txt):
            sub = m.group(1)
            # 拼接: 顶层 prefix 已在 include_router 时加,这里只加 local prefix
            if local_prefix and not sub.startswith(local_prefix):
                be_paths.add(local_prefix + sub)
            else:
                be_paths.add(sub)

    if not fe_orval.exists():
        return True, [{"status": "WARN", "reason": "orval generated 缺失,跳过前端路径检查"}]

    try:
        fe_txt = fe_orval.read_text(encoding="utf-8", errors="ignore")
    except OSError as e:
        return True, [{"status": "ERROR", "reason": str(e)}]
    # orval 生成: url: `/api/v1/market-data/kline`
    fe_paths: set[str] = set(re.findall(r'url:\s*`([^`]+)`', fe_txt))

    # 规范化: 去掉 /api/v1 前缀,统一前导 /,并将 ${param} 归一为 {param}
    def norm(p: str) -> str:
        s = re.sub(r"^/api/v\d+/?", "", p)
        if not s.startswith("/"):
            s = "/" + s
        # 把 orval 生成的 ${param} 归一为 OpenAPI 风格的 {param},避免假阳性
        s = re.sub(r"\$\{(\w+)\}", r"{\1}", s)
        return s

    # 第二步:把 OpenAPI 路径参数里的 snake_case 归一为 camelCase,
    # Python 后端用 snake_case(Pydantic/FastAPI 习惯),orval 生成 camelCase,
    # 两者是同一个参数,不能误判为孤儿端点。
    def snake_to_camel(name: str) -> str:
        parts = name.split("_")
        return parts[0] + "".join(p.capitalize() for p in parts[1:])

    def _snake_in_path(s: str) -> str:
        return re.sub(r"\{([a-z][a-z0-9]*_[a-z0-9_]+)\}", lambda m: "{" + snake_to_camel(m.group(1)) + "}", s)

    be_norm = {_snake_in_path(norm(p)) for p in be_paths}
    fe_norm = {norm(p) for p in fe_paths}
    only_be = sorted(be_norm - fe_norm)[:10]
    only_fe = sorted(fe_norm - be_norm)[:10]
    consistent = not (only_be or only_fe)

    return consistent, [{
        "status": "OK" if consistent else "INCONSISTENT",
        "backend_routes": len(be_norm),
        "frontend_routes": len(fe_norm),
        "orphaned_backend": only_be,
        "orphaned_frontend": only_fe,
    }]


# ===== D. WebSocket 通道 =====

def check_ws_channels(root: Path) -> tuple[bool, list[dict]]:
    # 启发式:扫描后端 broadcast 与前端 message type
    be_pattern_files = list((root / "backend").rglob("*ws*.py")) + list((root / "backend").rglob("*realtime*.py"))
    fe_pattern_files = list((root / "frontend" / "src" / "shared" / "hooks").rglob("*.ts*"))
    be_channels: set[str] = set()
    for p in be_pattern_files:
        try:
            txt = p.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for m in re.finditer(r'channel\s*=\s*["\']([^"\']+)["\']|broadcast\(\s*["\']([^"\']+)["\']', txt):
            be_channels.add(m.group(1) or m.group(2))
    fe_channels: set[str] = set()
    for p in fe_pattern_files:
        try:
            txt = p.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for m in re.finditer(r'type:\s*["\']([a-z_]+)["\']', txt):
            fe_channels.add(m.group(1))

    if not be_channels and not fe_channels:
        return True, [{"status": "SKIP", "reason": "未发现 WS 通道定义"}]

    only_be = be_channels - fe_channels
    only_fe = fe_channels - be_channels
    consistent = not (only_be or only_fe)
    return consistent, [{
        "status": "OK" if consistent else "INCONSISTENT",
        "backend_channels": sorted(be_channels),
        "frontend_channels": sorted(fe_channels),
        "only_in_backend": sorted(only_be),
        "only_in_frontend": sorted(only_fe),
    }]


# ===== main =====

def check(root: Path) -> dict:
    a_ok, a = check_enums(root)
    b_ok, b = check_error_codes(root)
    c_ok, c = check_api_paths(root)
    d_ok, d = check_ws_channels(root)
    overall = a_ok and b_ok and c_ok and d_ok
    return {
        "consistent": overall,
        "A_enum": a_ok,
        "B_error_codes": b_ok,
        "C_api_paths": c_ok,
        "D_ws_channels": d_ok,
        "details": {
            "A_enums": a,
            "B_error_codes": b,
            "C_api_paths": c,
            "D_ws_channels": d,
        },
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="consistency-check: 前后端类型一致性扫描")
    ap.add_argument("--root", default=".")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    root = Path(args.root).resolve()
    result = check(root)

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        today = __import__("datetime").date.today().isoformat()
        print(f"[consistency-check] {today}")
        print("-" * 50)
        a_icon = "[OK]" if result["A_enum"] else "[FAIL]"
        b_icon = "[OK]" if result["B_error_codes"] else "[FAIL]"
        c_icon = "[OK]" if result["C_api_paths"] else "[FAIL]"
        d_icon = "[OK]" if result["D_ws_channels"] else "[FAIL]"
        print(f"A. Enum consistency   {a_icon}  (4 enums)")
        print(f"B. Error code align   {b_icon}")
        print(f"C. API path align     {c_icon}")
        print(f"D. WS channel align   {d_icon}")
        print("-" * 50)
        # 打印失败详情
        labels_keys = [("A_enums", "A"), ("B_error_codes", "B"),
                       ("C_api_paths", "C"), ("D_ws_channels", "D")]
        for k, label in labels_keys:
            ok_field = {
                "A_enums": "A_enum",
                "B_error_codes": "B_error_codes",
                "C_api_paths": "C_api_paths",
                "D_ws_channels": "D_ws_channels",
            }[k]
            if not result[ok_field]:
                for d in result["details"][k]:
                    if d.get("status") == "INCONSISTENT":
                        print(f"\n[{label}] INCONSISTENT detail:")
                        print(f"   {json.dumps(d, ensure_ascii=False, indent=2)}")
        print(f"\nSTATUS: {'CONSISTENT' if result['consistent'] else 'INCONSISTENT'}")

    return 0 if result["consistent"] else 1


if __name__ == "__main__":
    sys.exit(main())
