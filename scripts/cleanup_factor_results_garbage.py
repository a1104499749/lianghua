"""
factor_results 垃圾数据清理脚本（v3.3 配套工具）

v3.3 修复发现的根因：factor_results.db 5.2 GB 中 33M 行包含大量 K_1M 垃圾数据，
time_key 不是真实日期字符串（如 '2026-04-27 10:42:00'），而是 pandas RangeIndex
数字字符串（'0'、'10'、'100'、'1000'...'99999'），原因是 v3.2 之前
SQLiteMarketDataRepository.get_kline 返回的 DataFrame.index = RangeIndex，
batch_compute 继承此 index 后 save_results 写入的 time_key 是索引数字。

使用：
    python scripts/cleanup_factor_results_garbage.py             # 默认只诊断不删除
    python scripts/cleanup_factor_results_garbage.py --apply     # 实际删除
    python scripts/cleanup_factor_results_garbage.py --keep K_DAY # 只保留 K_DAY

退出码：
    0 = 成功（无论是否执行删除）
    1 = 数据库错误
"""
from __future__ import annotations

# 强制 UTF-8 stdout（兼容 Windows 中文环境 PowerShell gbk 编码问题）
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

import argparse
import re
import sqlite3
from pathlib import Path

# K线 time_key 的合法格式示例：
#   K_DAY: "2026-04-27", "2026-04-27 00:00:00"
#   K_1M: "2026-04-27 10:42:00"
#   K_5M/15M/30M/60M: "2026-04-27 10:45:00"
# 不合法的（垃圾）：纯数字字符串 "0", "10", "100", "1000", "9999", "99999"
_VALID_TIME_KEY = re.compile(r"^\d{4}-\d{2}-\d{2}(\s+\d{2}:\d{2}(:\d{2})?)?$")


def is_valid_time_key(tk: str) -> bool:
    """time_key 是否像真实日期"""
    if not tk:
        return False
    return bool(_VALID_TIME_KEY.match(tk))


def diagnose(db_path: str) -> dict:
    """诊断 factor_results 表，返回各 (kline_type, time_key_valid) 组的行数"""
    if not Path(db_path).exists():
        print(f"[ERR] 数据库不存在: {db_path}")
        return {}

    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA cache_size=-20000")

    cur = conn.execute("SELECT COUNT(*) FROM factor_results")
    total = cur.fetchone()[0]
    print(f"[INFO] factor_results 总行数: {total:,}")

    if total == 0:
        conn.close()
        return {"total": 0, "groups": []}

    # 抽样 1000 条不同 time_key 判断合法性
    cur = conn.execute(
        "SELECT DISTINCT time_key FROM factor_results ORDER BY time_key LIMIT 1000"
    )
    sample_keys = [r[0] for r in cur.fetchall()]
    valid_sample = sum(1 for k in sample_keys if is_valid_time_key(k))
    print(f"[INFO] 抽样 1000 个 time_key: {valid_sample} 合法 / {1000 - valid_sample} 疑似垃圾")

    # 按 kline_type 统计行数
    cur = conn.execute(
        "SELECT kline_type, COUNT(*) c FROM factor_results GROUP BY kline_type ORDER BY c DESC"
    )
    type_counts = cur.fetchall()

    # 总体：基于"该 kline_type 下抽样 time_key 是否合法"判断该类型是否垃圾
    groups = []
    for ktype, count in type_counts:
        cur = conn.execute(
            "SELECT DISTINCT time_key FROM factor_results WHERE kline_type=? ORDER BY time_key LIMIT 100",
            (ktype,),
        )
        sample = [r[0] for r in cur.fetchall()]
        valid = sum(1 for k in sample if is_valid_time_key(k))
        is_garbage = valid < len(sample) * 0.5  # 超过 50% 不合法即视为垃圾
        groups.append({
            "kline_type": ktype,
            "rows": count,
            "sample_valid": valid,
            "sample_total": len(sample),
            "is_garbage": is_garbage,
        })

    conn.close()
    return {"total": total, "groups": groups}


def cleanup(db_path: str, keep_types: list[str], apply: bool) -> int:
    """清理垃圾数据（按 kline_type 维度）

    Args:
        db_path: 数据库路径
        keep_types: 保留的 kline_type 列表
        apply: True=实际删除，False=只诊断
    """
    if not Path(db_path).exists():
        print(f"❌ 数据库不存在: {db_path}")
        return 1

    info = diagnose(db_path)
    if not info.get("groups"):
        return 0

    print("\n=== 详细分组 ===")
    for g in info["groups"]:
        mark = "[GARBAGE]" if g["is_garbage"] else "[OK]"
        keep = "  [KEEP]" if g["kline_type"] in keep_types else ""
        print(
            f"  {g['kline_type']:12s}  rows={g['rows']:>12,}  "
            f"sample_valid={g['sample_valid']}/{g['sample_total']}  {mark}{keep}"
        )

    garbage_types = [
        g["kline_type"] for g in info["groups"]
        if g["is_garbage"] and g["kline_type"] not in keep_types
    ]
    if not garbage_types:
        print("\n[OK] 无需清理（没有垃圾数据或全部在保留列表）")
        return 0

    print(f"\n[PLAN] 计划删除 kline_type: {garbage_types}")
    placeholders = ",".join(["?"] * len(garbage_types))

    if not apply:
        print("[DRY-RUN] --apply 未指定，仅显示计划，未实际删除")
        print(f"   重新执行: python {sys.argv[0]} --apply")
        return 0

    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    try:
        cur = conn.execute(
            f"DELETE FROM factor_results WHERE kline_type IN ({placeholders})",
            garbage_types,
        )
        deleted = cur.rowcount
        conn.commit()
        # 释放空间
        conn.execute("VACUUM")
        print(f"\n[DONE] 已删除 {deleted:,} 行（kline_type={garbage_types}）")
        print(f"   数据库大小: {Path(db_path).stat().st_size / 1024 / 1024:.1f} MB")
    finally:
        conn.close()
    return 0


def main():
    parser = argparse.ArgumentParser(description="清理 factor_results 垃圾数据")
    parser.add_argument(
        "--db-path", default="data/factor_results.db",
        help="factor_results.db 路径（默认 data/factor_results.db）",
    )
    parser.add_argument(
        "--apply", action="store_true",
        help="实际执行删除（默认仅诊断）",
    )
    parser.add_argument(
        "--keep", nargs="+", default=["K_DAY", "K_WEEK", "K_MON", "K_QUARTER", "K_YEAR"],
        help="保留的 kline_type 列表（默认 K_DAY/WEEK/MON/QUARTER/YEAR）",
    )
    args = parser.parse_args()

    print(f"[INFO] 数据库路径: {args.db_path}")
    print(f"[INFO] 保留 kline_type: {args.keep}")
    print(f"[INFO] 模式: {'APPLY (实际删除)' if args.apply else 'DRY-RUN (仅诊断)'}\n")

    return cleanup(args.db_path, args.keep, args.apply)


if __name__ == "__main__":
    sys.exit(main())
