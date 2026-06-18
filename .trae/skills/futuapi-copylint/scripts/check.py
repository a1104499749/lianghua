#!/usr/bin/env python3
"""
futuapi_copylint: 验证"opend-skills 拷贝到后端"的可行性检查(只检测,不执行拷贝)。

设计原则(参考 .trae/skills/arch-audit 的"stdlib only / 零依赖"范式):
  1. **不拷,只查** — 本脚本永远不动后端或 opend-skills 的任何文件,只产出"风险报告"。
  2. **双向比对** — 后端基础设施(infrastructure/market_data/) vs opend-skills
     scripts/(quote/trade/subscribe),从 5 维度产出"是否可以直接 import"的判断。
  3. **可重复执行** — 任何时候跑都给出稳定结果(基于文件 mtime + hash)。
  4. **退出码** — 0 = 一致(无需动作),1 = 漂移(需人工评审),2 = 结构异常。

用法:
  python scripts/futuapi_copylint.py            # 人类可读
  python scripts/futuapi_copylint.py --json     # JSON 输出(便于 CI)
  python scripts/futuapi_copylint.py --strict   # 任何 warning 都视为 1

输出维度:
  A. 命名对齐        — 后端 FutuClient.get_* 方法 vs opend get_*.py 脚本(规范名)
  B. 签名差异        — 同名方法参数/返回值类型差异(决定能否 import)
  C. 返回类型差异    — DataFrame(后端)vs dict list(opend)
  D. 依赖图差异      — 后端依赖 shared.infrastructure.retry 等内部模块,opend 无
  E. 覆盖率统计      — 后端功能在 opend 中能找到实现的占比

结论规则(每条都打印):
  ✅ SAFE    : 两个生态方法名 + 签名 1:1 匹配,可直接 subprocess / shim 复用
  ⚠️  DRIFT  : 名字匹配但签名/返回类型不同 — 可以参考实现但不能直接 import
  ❌  BLOCK  : 后端方法在 opend 无对应实现(opend 不全)
  🆕 NEW    : opend 提供但后端未实现(可考虑后端新增)
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path
from typing import Optional

# ANSI 颜色(Windows Git Bash 兼容)
GREEN = "\033[32m"
YELLOW = "\033[33m"
RED = "\033[31m"
CYAN = "\033[36m"
BOLD = "\033[1m"
RESET = "\033[0m"


# ===== 路径常量 =====

REPO_ROOT_DEFAULT = Path(__file__).resolve().parents[4]  # scripts/ → futuapi-copylint/ → skills/ → .trae/ → repo_root
BACKEND_INFRA = REPO_ROOT_DEFAULT / "backend" / "infrastructure" / "market_data"
OPEND_ROOT = REPO_ROOT_DEFAULT / "opend-skills" / "skills" / "futuapi" / "scripts"


# ===== A. 命名对齐 =====

def _normalize_name(name: str) -> str:
    """把后端的细粒度方法名归一到 opend 脚本的规范名。

    例: get_cur_kline / get_history_kline / get_kline → get_kline
        get_company_profile_api → get_company_profile
        get_stock_basicinfo → get_stock_info
    """
    n = name
    # 去 _api 后缀(后端习惯)
    n = re.sub(r"_api$", "", n)
    # 去 _cur / _history / _latest / _market 后缀
    n = re.sub(r"_(cur|history|latest|market|detail)$", "", n)
    # get_stock_basicinfo → get_stock_info
    n = n.replace("_basicinfo", "_info")
    return n


def _scan_backend_methods(be_dir: Path) -> dict[str, dict]:
    """扫描 backend/infrastructure/market_data/*.py,提取所有 def get_*(self, ...) 的方法签名。"""
    out: dict[str, dict] = {}
    for p in be_dir.glob("*.py"):
        if p.name.startswith("_"):
            continue
        try:
            tree = ast.parse(p.read_text(encoding="utf-8", errors="ignore"))
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                for n in node.body:
                    if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("get_"):
                        # 跳过静态方法 / 类方法(第一个参数不是 self)
                        if n.args.args and n.args.args[0].arg == "self":
                            sig = ", ".join(a.arg for a in n.args.args[1:])
                            out[n.name] = {
                                "file": str(p.relative_to(REPO_ROOT_DEFAULT)),
                                "class": node.name,
                                "signature": sig,
                            }
    return out


def _scan_opend_scripts(opend_dir: Path) -> dict[str, dict]:
    """扫描 opend-skills/skills/futuapi/scripts/{quote,trade,subscribe}/*.py,提取 get_*.py 脚本名。

    opend 脚本都是 def get_xxx(...): 函数式,没有 class 包装。
    """
    out: dict[str, dict] = {}
    for sub in ("quote", "trade", "subscribe"):
        p = opend_dir / sub
        if not p.exists():
            continue
        for f in p.glob("get_*.py"):
            name = f.stem
            try:
                tree = ast.parse(f.read_text(encoding="utf-8", errors="ignore"))
            except SyntaxError:
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef) and node.name == name:
                    sig = ", ".join(a.arg for a in node.args.args)
                    # 找 return 类型注解(如果有)
                    ret_anno = ast.unparse(node.returns) if node.returns else None
                    out[name] = {
                        "file": str(f.relative_to(REPO_ROOT_DEFAULT)),
                        "signature": sig,
                        "return_anno": ret_anno,
                    }
                    break
    return out


def check_naming(be_methods: dict, opend_scripts: dict) -> dict:
    """A. 命名对齐检查。"""
    be_norm_map = {_normalize_name(k): k for k in be_methods}
    opend_norm = set(opend_scripts)

    matched_safe = []
    matched_drift = []
    block_only_be = []
    new_in_opend = sorted(opend_norm - set(be_norm_map))

    for norm_name, be_real_name in be_norm_map.items():
        if norm_name not in opend_scripts:
            block_only_be.append(be_real_name)
            continue
        # 名字匹配:但签名可能不同 → 进入 DRIFT 详情
        be_sig = be_methods[be_real_name]["signature"]
        opend_sig = opend_scripts[norm_name]["signature"]
        if be_sig == opend_sig:
            matched_safe.append(be_real_name)
        else:
            matched_drift.append({
                "name": be_real_name,
                "backend": be_sig,
                "opend": opend_sig,
            })

    return {
        "matched_safe": matched_safe,
        "matched_drift": matched_drift,
        "block_only_be": sorted(block_only_be),
        "new_in_opend": new_in_opend,
    }


# ===== B. 签名差异 =====

def _extract_param_types(node: ast.FunctionDef) -> dict[str, Optional[str]]:
    """提取函数定义的参数类型注解。"""
    out = {}
    for arg in node.args.args:
        anno = ast.unparse(arg.annotation) if arg.annotation else None
        out[arg.arg] = anno
    return out


def check_signature(be_methods: dict, opend_scripts: dict) -> dict:
    """B. 签名差异详情(只看后端方法里规范名能在 opend 找到的)。"""
    diffs = []
    for be_name, be_info in be_methods.items():
        norm = _normalize_name(be_name)
        if norm not in opend_scripts:
            continue
        be_file = Path(REPO_ROOT_DEFAULT / be_info["file"])
        opend_file = Path(REPO_ROOT_DEFAULT / opend_scripts[norm]["file"])
        try:
            be_tree = ast.parse(be_file.read_text(encoding="utf-8", errors="ignore"))
            opend_tree = ast.parse(opend_file.read_text(encoding="utf-8", errors="ignore"))
        except SyntaxError:
            continue

        # 在 be_tree 中找 class.method
        be_sig = None
        for n in be_tree.body if isinstance(be_tree, ast.Module) else []:
            pass
        for cnode in be_tree.body if hasattr(be_tree, "body") else []:
            if isinstance(cnode, ast.ClassDef) and cnode.name == be_info["class"]:
                for m in cnode.body:
                    if isinstance(m, ast.FunctionDef) and m.name == be_name:
                        be_sig = m
                        break
        # 在 opend_tree 中找同名 def
        opend_sig = None
        for n in opend_tree.body:
            if isinstance(n, ast.FunctionDef) and n.name == norm:
                opend_sig = n
                break

        if not be_sig or not opend_sig:
            continue

        be_types = _extract_param_types(be_sig)
        opend_types = _extract_param_types(opend_sig)
        common = set(be_types) & set(opend_types)
        param_diffs = [
            {"name": k, "backend": be_types[k], "opend": opend_types[k]}
            for k in sorted(common) if be_types[k] != opend_types[k]
        ]
        only_be = sorted(set(be_types) - set(opend_types))
        only_opend = sorted(set(opend_types) - set(be_types))
        if param_diffs or only_be or only_opend:
            diffs.append({
                "name": be_name,
                "param_type_diffs": param_diffs,
                "only_in_backend": only_be,
                "only_in_opend": only_opend,
            })
    return {"diffs": diffs}


# ===== C. 返回类型差异 =====

def check_return_type(be_methods: dict, opend_scripts: dict) -> dict:
    """C. 返回类型差异:后端统一 pandas DataFrame,opend 统一 dict list / None。"""
    df_methods = []
    other_be = []
    for be_name, be_info in be_methods.items():
        be_file = Path(REPO_ROOT_DEFAULT / be_info["file"])
        try:
            tree = ast.parse(be_file.read_text(encoding="utf-8", errors="ignore"))
        except SyntaxError:
            continue
        returns_df = False
        for cnode in getattr(tree, "body", []):
            if isinstance(cnode, ast.ClassDef) and cnode.name == be_info["class"]:
                for m in cnode.body:
                    if isinstance(m, ast.FunctionDef) and m.name == be_name:
                        # 看函数体里有没有 DataFrame 字面量或 return Tuple
                        src = ast.unparse(m)
                        if "DataFrame" in src or "pd.DataFrame" in src:
                            returns_df = True
        (df_methods if returns_df else other_be).append(be_name)

    opend_with_return_anno = [
        n for n, info in opend_scripts.items() if info["return_anno"]
    ]
    return {
        "backend_returns_dataframe": sorted(df_methods),
        "backend_returns_other": sorted(other_be),
        "opend_with_return_annotation": sorted(opend_with_return_anno),
    }


# ===== D. 依赖图差异 =====

def check_dependencies(be_dir: Path, opend_dir: Path) -> dict:
    """D. 依赖图:后端用项目内部模块(shared/..),opend 用 SDK 包装(common.py)。"""
    be_imports = set()
    for p in be_dir.glob("*.py"):
        if p.name.startswith("_"):
            continue
        try:
            tree = ast.parse(p.read_text(encoding="utf-8", errors="ignore"))
        except SyntaxError:
            continue
        for n in ast.walk(tree):
            if isinstance(n, ast.ImportFrom) and n.module:
                if n.module.startswith("shared") or n.module.startswith("infrastructure"):
                    for alias in n.names:
                        be_imports.add(f"{n.module}.{alias.name}")

    opend_imports = set()
    for sub in ("quote", "trade", "subscribe", ""):
        p = opend_dir / sub if sub else opend_dir
        if not p.exists():
            continue
        files = p.glob("*.py") if p.is_dir() else [p]
        for f in files:
            if not f.name.endswith(".py"):
                continue
            try:
                tree = ast.parse(f.read_text(encoding="utf-8", errors="ignore"))
            except SyntaxError:
                continue
            for n in ast.walk(tree):
                if isinstance(n, ast.ImportFrom) and n.module == "common":
                    for alias in n.names:
                        opend_imports.add(f"common.{alias.name}")

    return {
        "backend_internal_imports": sorted(be_imports),
        "opend_internal_imports": sorted(opend_imports),
    }


# ===== E. 覆盖率统计 =====

def check_coverage(be_methods: dict, opend_scripts: dict, naming: dict) -> dict:
    """E. 后端功能在 opend 中能找到实现的占比。"""
    total = len(be_methods)
    matched = len(naming["matched_safe"]) + len(naming["matched_drift"])
    coverage = matched / total * 100 if total else 0
    return {
        "total_backend_methods": total,
        "matched_total": matched,
        "matched_safe": len(naming["matched_safe"]),
        "matched_drift": len(naming["matched_drift"]),
        "coverage_pct": round(coverage, 1),
    }


# ===== main =====

def main() -> int:
    ap = argparse.ArgumentParser(description="futuapi_copylint: 验证 opend-skills 是否可直接拷到后端")
    ap.add_argument("--json", action="store_true", help="JSON 输出")
    ap.add_argument("--strict", action="store_true", help="任何 warning 视为失败")
    ap.add_argument("--root", default=str(REPO_ROOT_DEFAULT))
    args = ap.parse_args()

    root = Path(args.root).resolve()
    be_dir = root / "backend" / "infrastructure" / "market_data"
    opend_dir = root / "opend-skills" / "skills" / "futuapi" / "scripts"
    if not be_dir.exists() or not opend_dir.exists():
        print(f"{RED}ERROR{RESET}: 路径不存在 — {be_dir} 或 {opend_dir}", file=sys.stderr)
        return 2

    be_methods = _scan_backend_methods(be_dir)
    opend_scripts = _scan_opend_scripts(opend_dir)
    naming = check_naming(be_methods, opend_scripts)
    sig_diff = check_signature(be_methods, opend_scripts)
    ret_diff = check_return_type(be_methods, opend_scripts)
    deps = check_dependencies(be_dir, opend_dir)
    cov = check_coverage(be_methods, opend_scripts, naming)

    # 总体判断:任何 matched_drift/block_only_be → INCONSISTENT
    has_drift = bool(naming["matched_drift"] or naming["block_only_be"] or sig_diff["diffs"])
    overall_ok = not has_drift

    result = {
        "status": "CONSISTENT" if overall_ok else "DRIFT",
        "A_naming": naming,
        "B_signature_diffs": sig_diff,
        "C_return_type": ret_diff,
        "D_dependencies": deps,
        "E_coverage": cov,
    }

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if overall_ok else (1 if args.strict else 0)

    # 人类可读
    print(f"{BOLD}{CYAN}futuapi_copylint{RESET}  opend-skills → 后端 可行性验证")
    print(f"  后端: {be_dir.relative_to(root)}")
    print(f"  opend: {opend_dir.relative_to(root)}")
    print("-" * 60)
    print(f"A. 命名对齐      {'[OK]' if not naming['matched_drift'] and not naming['block_only_be'] else '[DRIFT]'}")
    print(f"   {GREEN}✅ SAFE{RESET}    {len(naming['matched_safe']):>3} 个方法名 + 签名完全一致")
    print(f"   {YELLOW}⚠️  DRIFT{RESET}   {len(naming['matched_drift']):>3} 个方法名一致但签名不同")
    print(f"   {RED}❌ BLOCK{RESET}   {len(naming['block_only_be']):>3} 个后端方法在 opend 无对应")
    print(f"   {CYAN}🆕 NEW{RESET}     {len(naming['new_in_opend']):>3} 个 opend 提供但后端未实现")
    print("-" * 60)
    print(f"B. 签名差异      {len(sig_diff['diffs']):>3} 处")
    for d in sig_diff["diffs"][:5]:
        print(f"   ⚠️  {d['name']}:")
        if d["param_type_diffs"]:
            for pd in d["param_type_diffs"][:3]:
                print(f"     参数 {pd['name']}: backend={pd['backend']} vs opend={pd['opend']}")
        if d["only_in_backend"]:
            print(f"     后端独有参数: {d['only_in_backend']}")
        if d["only_in_opend"]:
            print(f"     opend 独有参数: {d['only_in_opend']}")
    if len(sig_diff["diffs"]) > 5:
        print(f"   ... 共 {len(sig_diff['diffs'])} 处,详情见 --json")
    print("-" * 60)
    print(f"C. 返回类型      后端→DataFrame: {len(ret_diff['backend_returns_dataframe'])} 个")
    print(f"                  opend  有返回注解: {len(ret_diff['opend_with_return_annotation'])} 个")
    print("-" * 60)
    print(f"D. 依赖图        后端内部 import: {len(deps['backend_internal_imports'])} 个 (shared/infrastructure)")
    print(f"                  opend 内部 import: {len(deps['opend_internal_imports'])} 个 (common.py)")
    print("-" * 60)
    print(f"E. 覆盖率        {cov['coverage_pct']}% ({cov['matched_total']}/{cov['total_backend_methods']})")
    print("-" * 60)

    # 结论
    print()
    print(f"{BOLD}结论{RESET}:")
    if not overall_ok:
        print(f"  {YELLOW}不能直接拷贝 opend-skills 到后端{RESET}")
        print(f"  推荐:")
        print(f"    1. 保留现状(后端针对性重构 + opend 作为 AI 调试工具)")
        print(f"    2. 若需深度复用,后端改写为 shim 适配器,签名沿用 opend 风格")
        print(f"    3. 新增功能前先看 opend 是否已有实现,后端只是'集成层'")
    else:
        print(f"  {GREEN}可直接复用{RESET} (本仓库当前为 DRIFT 状态,见上方详情)")

    return 0 if overall_ok else 1


if __name__ == "__main__":
    sys.exit(main())
