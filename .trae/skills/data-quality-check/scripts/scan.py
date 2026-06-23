#!/usr/bin/env python3
"""data-quality-check: 扫描数据基础设施层 8 条质量硬约束。

Usage: python scan.py [--root <project_root>] [--json]
Exit:  0 = 全 PASS, 1 = 有 FAIL
Stdlib only, zero dependency, < 2s.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

# Windows 下强制 stdout/stderr 使用 UTF-8，避免中文乱码
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

GREEN = "\033[32m"
RED = "\033[31m"
YELLOW = "\033[33m"
RESET = "\033[0m"

# 8 类数据类型关键字
DATA_TYPES = {
    "kline": ["kline", "KLine", "K线"],
    "factor": ["factor", "Factor", "因子"],
    "signal": ["signal", "Signal", "信号"],
    "position": ["position", "Position", "holding", "Holding", "持仓"],
    "risk": ["risk", "Risk", "风控"],
    "alert": ["alert", "Alert", "预警"],
    "backtest": ["backtest", "Backtest", "回测"],
    "realtime": ["realtime", "Realtime", "实时行情", "quote", "Quote"],
}

# 6 层质量校验关键字
QUALITY_LAYERS = {
    "completeness": ["completeness", "完整", "missing", "非空", "not_null"],
    "format": ["format", "格式", "schema", "类型", "dtype"],
    "logic": ["logic", "逻辑", "consistency", "一致"],
    "timeline": ["timeline", "时序", "顺序", "order", "连续"],
    "outlier": ["outlier", "异常值", "iqr", "zscore", "极值"],
    "score": ["score", "评分", "quality_score", "质量分"],
}


def _read_all_py(root: Path, subdirs: tuple[str, ...]) -> list[tuple[Path, str]]:
    """读取指定子目录下所有 .py 文件内容，返回 [(path, text), ...]。"""
    files: list[tuple[Path, str]] = []
    for sub in subdirs:
        d = root / sub
        if not d.exists():
            continue
        for p in d.rglob("*.py"):
            try:
                txt = p.read_text(encoding="utf-8", errors="ignore")
                files.append((p, txt))
            except OSError:
                continue
    return files


def check(root: Path) -> list[dict]:
    """执行 8 条质量约束检查。"""
    results: list[dict] = []

    backend_dir = root / "backend"
    domains_dir = backend_dir / "domains"
    infra_dir = backend_dir / "infrastructure"

    py_files = _read_all_py(root, ("backend/domains", "backend/infrastructure", "backend/shared"))

    # ─── 1. 每个数据类型有对应 validator ───
    validator_files: list[str] = []
    for p, txt in py_files:
        if re.search(r"class\s+\w*Validator|def\s+validate_\w+|class\s+\w*QualityChecker", txt):
            validator_files.append(str(p.relative_to(root)))

    # 检查 8 类数据是否都有 validator 覆盖
    covered_types: set[str] = set()
    for rel_path in validator_files:
        for dtype, keywords in DATA_TYPES.items():
            for kw in keywords:
                if kw.lower() in rel_path.lower():
                    covered_types.add(dtype)
                    break

    missing_types = [t for t in DATA_TYPES if t not in covered_types]
    results.append({
        "id": 1,
        "name": "8 类数据 validator 覆盖",
        "pass": len(missing_types) == 0,
        "detail": f"{len(covered_types)}/8 类覆盖, validator 文件 {len(validator_files)} 个"
                  + (f", 缺失: {missing_types}" if missing_types else ""),
        "fix": f"为 {missing_types} 添加对应的 Validator 类" if missing_types else "",
    })

    # ─── 2. 质量校验 6 层完整 ───
    all_text = "\n".join(txt for _, txt in py_files)
    covered_layers: set[str] = set()
    for layer, keywords in QUALITY_LAYERS.items():
        for kw in keywords:
            if re.search(kw, all_text, re.IGNORECASE):
                covered_layers.add(layer)
                break

    missing_layers = [l for l in QUALITY_LAYERS if l not in covered_layers]
    results.append({
        "id": 2,
        "name": "6 层质量校验完整",
        "pass": len(missing_layers) == 0,
        "detail": f"{len(covered_layers)}/6 层存在"
                  + (f", 缺失: {missing_layers}" if missing_layers else ""),
        "fix": f"补充 {missing_layers} 层质量校验逻辑" if missing_layers else "",
    })

    # ─── 3. 质量事件通过 EventBus 发布 ───
    quality_event_hits: list[str] = []
    for p, txt in py_files:
        if re.search(r"QUALITY_ISSUE|ASSET_ERROR|QualityIssue|AssetError|quality.*issue", txt, re.IGNORECASE):
            # 进一步检查是否有 publish / event_bus 调用
            if re.search(r"publish|emit|dispatch|EventBus|event_bus", txt, re.IGNORECASE):
                quality_event_hits.append(str(p.relative_to(root)))

    results.append({
        "id": 3,
        "name": "质量事件 EventBus 发布",
        "pass": len(quality_event_hits) > 0,
        "detail": f"{len(quality_event_hits)} 个文件发布质量事件" if quality_event_hits else "0 hits",
        "fix": "在 validator 中通过 EventBus.publish(QualityIssueEvent) 发布质量事件" if not quality_event_hits else "",
    })

    # ─── 4. 缓存键格式正确 ───
    cache_key_pattern = re.compile(
        r"(?:cache|Cache)\.(?:set|get)\s*\(\s*['\"]"
        r"(\w+):([A-Za-z0-9.]+):(\w+)(?::v?\d+)?['\"]"
    )
    bad_cache_keys: list[str] = []
    good_cache_count = 0
    for p, txt in py_files:
        # 查找缓存 set/get 调用
        for m in re.finditer(r"(?:cache|Cache)\.(?:set|get)\s*\(\s*['\"]([^'\"]+)['\"]", txt, re.IGNORECASE):
            key = m.group(1)
            # 检查是否符合 {asset_type}:{symbol}:{period}[:version] 格式
            parts = key.split(":")
            if len(parts) >= 3 and parts[0] and parts[1] and parts[2]:
                good_cache_count += 1
            else:
                bad_cache_keys.append(f"{p.relative_to(root)}: {key}")

    # 也检查 f-string 形式的缓存键
    for p, txt in py_files:
        for m in re.finditer(r"f['\"](\w+):\{[^}]+\}:\{[^}]+\}(?::\{[^}]+\})?['\"]", txt):
            good_cache_count += 1

    total_cache_refs = good_cache_count + len(bad_cache_keys)
    cache_pass = total_cache_refs > 0 and len(bad_cache_keys) == 0
    results.append({
        "id": 4,
        "name": "缓存键格式规范 (asset_type:symbol:period[:version])",
        "pass": cache_pass,
        "detail": f"规范键 {good_cache_count} 个, 不规范 {len(bad_cache_keys)} 个"
                  if total_cache_refs > 0 else "未检测到缓存键引用",
        "fix": "缓存键统一使用 {asset_type}:{symbol}:{period}:{version} 格式" if bad_cache_keys else "",
    })

    # ─── 5. 质量评分 0-100 分，低于 60 分禁止下游计算 ───
    has_score = bool(re.search(r"quality.*score|score.*0.*100|质量评分|score\s*(?:>=|>|<=|<)\s*60", all_text, re.IGNORECASE))
    has_guard = bool(re.search(r"score\s*(?:>=|>)\s*60|quality_score\s*(?:>=|>)\s*60|if.*score.*60", all_text, re.IGNORECASE))
    results.append({
        "id": 5,
        "name": "质量评分 0-100 + 低于 60 分禁止下游",
        "pass": has_score and has_guard,
        "detail": f"score 字段: {'有' if has_score else '无'}, 60分守卫: {'有' if has_guard else '无'}",
        "fix": "添加 quality_score 字段(0-100) 和下游计算入口的 score >= 60 守卫" if not (has_score and has_guard) else "",
    })

    # ─── 6. 质量问题有修复建议（非空 fix 字段） ───
    has_fix_field = bool(re.search(r"\bfix\b|\bsuggestion\b|修复建议|suggest", all_text, re.IGNORECASE))
    # 检查是否在质量事件/异常类中
    fix_in_quality = False
    for p, txt in py_files:
        if re.search(r"quality|Quality|QualityIssue|AssetError", txt, re.IGNORECASE):
            if re.search(r"\bfix\b|\bsuggestion\b|修复建议", txt, re.IGNORECASE):
                fix_in_quality = True
                break

    results.append({
        "id": 6,
        "name": "质量问题有修复建议 (fix 字段非空)",
        "pass": fix_in_quality,
        "detail": "质量事件含 fix/suggestion 字段" if fix_in_quality else "未检测到 fix 字段",
        "fix": "在 QualityIssueEvent / 质量异常类中添加 fix 字段，给出具体修复建议" if not fix_in_quality else "",
    })

    # ─── 7. 实时数据有格式校验 ───
    realtime_files: list[str] = []
    realtime_validation = {"not_null": False, "positive": False, "time_format": False}

    for p, txt in py_files:
        rel = str(p.relative_to(root)).lower()
        if "realtime" in rel or "quote" in rel or "push" in rel or "sink" in rel or "handler" in rel:
            if "market_data" in rel or "realtime" in rel:
                realtime_files.append(str(p.relative_to(root)))
                if re.search(r"not\s+None|is\s+not\s+None|required|非空|not_null|if.*(?:data|quote|tick).*is\s+None", txt, re.IGNORECASE):
                    realtime_validation["not_null"] = True
                if re.search(r">\s*0|positive|正数|price\s*>\s*0|volume\s*>=\s*0", txt, re.IGNORECASE):
                    realtime_validation["positive"] = True
                if re.search(r"datetime|timestamp|time.*format|时间格式|strptime|fromisoformat", txt, re.IGNORECASE):
                    realtime_validation["time_format"] = True

    passed_validations = sum(1 for v in realtime_validation.values() if v)
    results.append({
        "id": 7,
        "name": "实时数据格式校验（非空/正数/时间格式）",
        "pass": all(realtime_validation.values()),
        "detail": f"{passed_validations}/3 项校验, 实时文件 {len(realtime_files)} 个"
                  + f", 缺失: {[k for k, v in realtime_validation.items() if not v]}"
                  if not all(realtime_validation.values()) else "",
        "fix": "在实时行情推送路径中补充非空校验 / 正数校验 / 时间格式校验" if not all(realtime_validation.values()) else "",
    })

    # ─── 8. 回测结果有完整性校验 ───
    backtest_validation = {"nav_continuous": False, "trades_complete": False, "no_nan": False}
    backtest_files: list[str] = []

    for p, txt in py_files:
        rel = str(p.relative_to(root)).lower()
        if "backtest" in rel:
            backtest_files.append(str(p.relative_to(root)))
            if re.search(r"nav.*连续|净值.*连续|continuous|nav.*curve|equity.*curve", txt, re.IGNORECASE):
                backtest_validation["nav_continuous"] = True
            if re.search(r"trades.*完整|交易记录.*完整|trade.*record.*complete", txt, re.IGNORECASE):
                backtest_validation["trades_complete"] = True
            if re.search(r"nan|NaN|isna|isnull|空值检查", txt, re.IGNORECASE):
                backtest_validation["no_nan"] = True

    passed_bt = sum(1 for v in backtest_validation.values() if v)
    results.append({
        "id": 8,
        "name": "回测结果完整性校验（净值连续/交易完整/无NaN）",
        "pass": all(backtest_validation.values()),
        "detail": f"{passed_bt}/3 项校验, 回测文件 {len(backtest_files)} 个"
                  + f", 缺失: {[k for k, v in backtest_validation.items() if not v]}"
                  if not all(backtest_validation.values()) else "",
        "fix": "在回测引擎输出端补充净值曲线连续性 / 交易记录完整性 / NaN 检查" if not all(backtest_validation.values()) else "",
    })

    return results


def main() -> int:
    ap = argparse.ArgumentParser(description="data-quality-check: 8 条数据质量硬约束扫描")
    ap.add_argument("--root", default=".", help="项目根目录")
    ap.add_argument("--json", action="store_true", help="输出 JSON 格式")
    args = ap.parse_args()

    root = Path(args.root).resolve()
    if not (root / "backend").exists():
        print(f"[FAIL] {root} 不是项目根（缺 backend/）", file=sys.stderr)
        return 1

    results = check(root)
    passed = sum(1 for r in results if r["pass"])
    failed = len(results) - passed

    if args.json:
        print(json.dumps({"results": results, "pass": passed, "fail": failed}, ensure_ascii=False, indent=2))
    else:
        from datetime import datetime
        ts = datetime.now().strftime("%Y-%m-%d %H:%M")
        print(f"[data-quality-check] {ts}")
        print("━" * 40)
        for r in results:
            mark = f"{GREEN}OK{RESET}" if r["pass"] else f"{RED}FAIL{RESET}"
            print(f"{mark} {r['id']:2}. {r['name']:<32}  ({r['detail']})")
            if not r["pass"] and r["fix"]:
                print(f"   {YELLOW}FIX:{RESET} {r['fix']}")
        print("━" * 40)
        print(f"PASS: {passed}/{len(results)}  FAIL: {failed}/{len(results)}")

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
