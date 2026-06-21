#!/usr/bin/env python3
"""_count_lines.py — 日志文件结构化分析工具（v1.0，2026-06-21）

目的
----
快速统计一个日志文件的结构特征：总行数、按级别（INFO/WARNING/ERROR/CRITICAL）
分组、Traceback 块计数、RuntimeError 出现次数、Top-N 高频模块等。

历史 issue（v0 — 已废弃）
---------------------------
v0 临时脚本（对话上下文清理时已被删除）存在两个 P0 issue：
  - Issue 1: 硬编码绝对路径 `I:\\Project\\lianghua\\日志.txt`，部署到其他机器即崩
  - Issue 2: `open(path, 'rb').read()` 未关闭文件句柄，依赖 CPython refcount GC，
    在 PyPy / 长生命周期进程 / 异常路径下会泄漏 fd

v1 重写（v0 issue 全部清零）：
  - 路径来源：环境变量 LOG_PATH > 命令行参数 > 默认 "日志.txt"
  - 全部文件 IO 用 `with` 语句（自动关闭，异常安全）
  - 编码自动探测（UTF-8 → UTF-8-sig → GB18030）
  - 现代 Python 3.13（pathlib、结构模式匹配、argparse）

用法
----
    # 默认读 ./日志.txt
    python _count_lines.py

    # 自定义路径（命令行优先于环境变量）
    python _count_lines.py --path I:\\var\\log\\app.log

    # 通过环境变量（CI / Docker / 跨环境推荐）
    set LOG_PATH=I:\\var\\log\\app.log
    python _count_lines.py

    # JSON 输出（机器可读）
    python _count_lines.py --json

    # 限定 Top-N 高频模块
    python _count_lines.py --top 20

退出码
------
    0 = 正常完成
    2 = 文件路径未设置且 LOG_PATH 为空
    3 = 文件不存在
    4 = 编码无法识别
    5 = 读取异常
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Final, NamedTuple

# ---------------------------------------------------------------------------
# 常量
# ---------------------------------------------------------------------------

DEFAULT_LOG_PATH: Final[str] = "日志.txt"
ENV_LOG_PATH: Final[str] = "LOG_PATH"

# 日志级别识别（与 stdlib logging 命名一致；大写、小写、大小写混合都识别）
LEVEL_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"\b(?P<level>DEBUG|INFO|WARNING|WARN|ERROR|CRITICAL|FATAL)\b",
    re.IGNORECASE,
)

# 关键错误信号词
TRACEBACK_MARKER: Final[str] = "Traceback (most recent call last):"
RUNTIME_ERROR_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"RuntimeError\s*:", re.IGNORECASE,
)

# 编码探测顺序（与 conversation-diary skill 保持一致）
ENCODING_CANDIDATES: Final[tuple[str, ...]] = ("utf-8", "utf-8-sig", "gb18030")

# 颜色
_GREEN: Final[str] = "\033[32m"
_RED: Final[str] = "\033[31m"
_YELLOW: Final[str] = "\033[33m"
_CYAN: Final[str] = "\033[36m"
_BOLD: Final[str] = "\033[1m"
_RESET: Final[str] = "\033[0m"


# ---------------------------------------------------------------------------
# 数据结构
# ---------------------------------------------------------------------------


class LogReport(NamedTuple):
    """日志结构化报告（不可变，便于 JSON 序列化与跨函数传递）"""

    path: str
    total_lines: int
    encoding: str
    level_counts: dict[str, int]
    traceback_blocks: int
    runtime_error_count: int
    top_modules: list[tuple[str, int]]
    first_line: str
    last_line: str


# ---------------------------------------------------------------------------
# 核心：路径解析（修复 v0 Issue 1 — 硬编码路径）
# ---------------------------------------------------------------------------


def resolve_log_path(cli_path: str | None) -> Path:
    """路径解析优先级：CLI 参数 > 环境变量 LOG_PATH > 内置默认值。

    v0 issue 修复：v0 硬编码 `I:\\Project\\lianghua\\日志.txt`，跨环境即崩。
    v1 设计：三层 fallback + 显式错误码。
    """
    raw = cli_path or os.environ.get(ENV_LOG_PATH) or DEFAULT_LOG_PATH
    if not raw.strip():
        print(f"{_RED}ERROR{_RESET}: 日志路径为空（CLI/ENV/默认值均为空）", file=sys.stderr)
        sys.exit(2)
    return Path(raw)


# ---------------------------------------------------------------------------
# 核心：读取（修复 v0 Issue 2 — 文件句柄泄漏）
# ---------------------------------------------------------------------------


def read_text_with_encoding_detect(path: Path) -> tuple[str, str]:
    """读取文本文件 + 编码自动探测。

    v0 issue 修复：v0 用 `open(path, 'rb').read()`——CPython refcount 路径下
    GC 兜底关闭，但在 PyPy / 异常路径 / 长生命周期进程会泄漏 fd。
    v1 设计：with 语句 + 编码探测。
    """
    for enc in ENCODING_CANDIDATES:
        try:
            with path.open("r", encoding=enc) as f:  # noqa: S314 — 路径已校验
                return f.read(), enc
        except UnicodeDecodeError:
            continue
        except OSError as e:
            print(f"{_RED}ERROR{_RESET}: 读取失败 {path}: {e}", file=sys.stderr)
            sys.exit(5)
    print(f"{_RED}ERROR{_RESET}: 无法识别编码（已尝试 {ENCODING_CANDIDATES}）", file=sys.stderr)
    sys.exit(4)
    # 不可达；显式返回满足类型检查
    return "", "unknown"


# ---------------------------------------------------------------------------
# 核心：分析
# ---------------------------------------------------------------------------


def _extract_module(line: str) -> str | None:
    """提取日志行中的模块名（格式：`module.name:line_no`）。

    示例：
        "applications.market_data.prefetch:134 - xxx" -> "applications.market_data.prefetch"
        "domains.factor.services:311" -> "domains.factor.services"
    """
    match = re.search(r"([A-Za-z_][\w.]*):\d+", line)
    return match.group(1) if match else None


def analyze_log(path: Path, top_n: int = 10) -> LogReport:
    """执行结构化分析。

    单一职责：纯函数（除 IO），输入路径 + Top-N，输出不可变报告。
    """
    if not path.exists():
        print(f"{_RED}ERROR{_RESET}: 文件不存在: {path}", file=sys.stderr)
        sys.exit(3)

    text, encoding = read_text_with_encoding_detect(path)

    # 用 \n split（CRLF 自动兼容 — splitlines() 行为相同）
    raw_lines = text.split("\n")
    level_counter: Counter[str] = Counter()
    module_counter: Counter[str] = Counter()
    traceback_blocks = 0
    runtime_error_count = 0
    in_traceback = False

    for line in raw_lines:
        # 级别统计
        if level_match := LEVEL_PATTERN.search(line):
            level_counter[level_match.group("level").upper()] += 1

        # Traceback 块（从 "Traceback (...)" 开始，下一行开始缩进）
        if TRACEBACK_MARKER in line:
            traceback_blocks += 1
            in_traceback = True
            continue
        if in_traceback:
            # Traceback 结束条件：遇到非缩进行，或缩进小于 4 空格
            if line and not line.startswith((" ", "\t")):
                in_traceback = False

        # RuntimeError 计数
        if RUNTIME_ERROR_PATTERN.search(line):
            runtime_error_count += 1

        # 模块统计
        if module := _extract_module(line):
            module_counter[module] += 1

    return LogReport(
        path=str(path),
        total_lines=len(raw_lines),
        encoding=encoding,
        level_counts=dict(level_counter),
        traceback_blocks=traceback_blocks,
        runtime_error_count=runtime_error_count,
        top_modules=module_counter.most_common(top_n),
        first_line=raw_lines[0] if raw_lines else "",
        last_line=raw_lines[-1] if raw_lines else "",
    )


# ---------------------------------------------------------------------------
# 渲染
# ---------------------------------------------------------------------------


def render_human(report: LogReport) -> str:
    """人类可读报告（含 ANSI 颜色）。"""
    lines: list[str] = [
        f"{_BOLD}[log-analyzer] 2026-06-21 v1.0{_RESET}",
        "━" * 50,
        f"路径:       {report.path}",
        f"编码:       {report.encoding}",
        f"总行数:     {report.total_lines}",
        "",
        f"{_BOLD}按日志级别统计:{_RESET}",
    ]
    # 固定顺序：CRITICAL > ERROR > WARNING > INFO > DEBUG > 其他
    level_order = ("CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG")
    shown = set()
    for level in level_order:
        count = report.level_counts.get(level, 0)
        if count == 0:
            continue
        color = {
            "CRITICAL": _RED + _BOLD,
            "ERROR": _RED,
            "WARNING": _YELLOW,
            "INFO": _CYAN,
            "DEBUG": _RESET,
        }.get(level, _RESET)
        lines.append(f"  {color}{level:<8}{_RESET} {count:>6}")
        shown.add(level)
    # 未识别的级别（FATAL 等）
    for level, count in report.level_counts.items():
        if level not in shown:
            lines.append(f"  {level:<8} {count:>6}")

    lines.extend([
        "",
        f"{_BOLD}关键错误信号:{_RESET}",
        f"  Traceback 块:       {report.traceback_blocks}",
        f"  RuntimeError 出现:  {report.runtime_error_count}",
        "",
        f"{_BOLD}Top-{len(report.top_modules)} 高频模块:{_RESET}",
    ])
    for module, count in report.top_modules:
        lines.append(f"  {module:<48} {count:>5}")

    lines.extend([
        "",
        f"{_BOLD}首/末行:{_RESET}",
        f"  首: {report.first_line[:120]}",
        f"  末: {report.last_line[:120]}",
        "━" * 50,
    ])
    return "\n".join(lines)


def render_json(report: LogReport) -> str:
    """机器可读 JSON（CI / 流水线友好）。"""
    payload = {
        "path": report.path,
        "encoding": report.encoding,
        "total_lines": report.total_lines,
        "level_counts": report.level_counts,
        "traceback_blocks": report.traceback_blocks,
        "runtime_error_count": report.runtime_error_count,
        "top_modules": [
            {"module": m, "count": c} for m, c in report.top_modules
        ],
        "first_line": report.first_line[:200],
        "last_line": report.last_line[:200],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------------------
# 入口
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    """CLI 入口（argparse + 显式退出码）。"""
    parser = argparse.ArgumentParser(
        prog="_count_lines",
        description="日志文件结构化分析（v1.0，2026-06-21）",
    )
    parser.add_argument(
        "--path",
        help="日志文件路径（优先级：CLI > LOG_PATH 环境变量 > 内置默认 '日志.txt'）",
    )
    parser.add_argument(
        "--top",
        type=int,
        default=10,
        help="Top-N 高频模块（默认 10）",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="输出 JSON 格式（机器可读）",
    )
    args = parser.parse_args(argv)

    path = resolve_log_path(args.path)
    report = analyze_log(path, top_n=args.top)

    if args.as_json:
        print(render_json(report))
    else:
        print(render_human(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
