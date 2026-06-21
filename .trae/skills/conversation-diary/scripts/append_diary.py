#!/usr/bin/env python3
"""对话日记追加脚本（v2 — 待办文件工作流）

设计目标
=========
1. **避免临时脚本反模式**：AI 只需 Write 一个 `.pending-entry.md` 文件，
   脚本读取后原子提交到正式日记，**无需每次创建/删除 Python 脚本**。
2. **UTF-8 强制**：正式日记永远 UTF-8；旧 GBK 文件通过 `migrate` 子命令一次性迁移。
3. **编码自动探测**：读侧按 utf-8 → utf-8-sig → gb18030 顺序尝试，兼容历史文件。
4. **零新依赖**：仅用标准库（不引入 chardet）。

子命令
======

1. ``peek`` — 查看当前最大编号
   ::

       python append_diary.py peek

2. ``commit`` — 读取 ``.pending-entry.md``，追加到正式日记（推荐工作流）
   ::

       # AI 先 Write .pending-entry.md（纯文本，无编号、无时间戳）
       # 然后运行：
       python append_diary.py commit --title "修复XX bug"

3. ``migrate`` — 一次性将损坏/非 UTF-8 旧文件迁移为标准 UTF-8
   ::

       python append_diary.py migrate

4. ``append`` — 旧版 stdin 追加（保留向后兼容，建议用 commit 替代）
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime
from pathlib import Path

# ---- 路径常量（单文件，无外部依赖） ----
PROJECT_ROOT = Path(__file__).resolve().parents[4]
DIARY_FILE = PROJECT_ROOT / "docs" / "diary" / "conversation-diary1.md"
PENDING_FILE = PROJECT_ROOT / "docs" / "diary" / ".pending-entry.md"

ENTRY_PATTERN = re.compile(r"^###\s*第(\d+)条", re.MULTILINE)
SEPARATOR = "---"

# 读侧编码探测顺序（按概率从高到低）
READ_ENCODINGS = ("utf-8", "utf-8-sig", "gb18030")


# ========== 工具函数 ==========

def read_text_auto(path: Path) -> str:
    """按 utf-8 → utf-8-sig → gb18030 顺序尝试解码，失败抛异常。"""
    raw = path.read_bytes()
    last_err: Exception | None = None
    for enc in READ_ENCODINGS:
        try:
            return raw.decode(enc)
        except UnicodeDecodeError as e:
            last_err = e
    raise UnicodeDecodeError(
        f"无法用 {READ_ENCODINGS} 任何编码解码 {path}（最后错误: {last_err}）"
    )


def write_text_utf8(path: Path, content: str) -> None:
    """写 UTF-8（无 BOM）+ 末尾换行 + 写后回读验证。"""
    if not content.endswith("\n"):
        content += "\n"
    path.write_bytes(content.encode("utf-8"))
    # 写后回读验证：发现不一致立刻 abort，避免再次污染
    verified = path.read_bytes().decode("utf-8")
    if verified != content:
        raise RuntimeError(f"写后回读校验失败: {path}")


def get_max_entry_number(content: str) -> int:
    numbers = ENTRY_PATTERN.findall(content)
    if not numbers:
        return 0
    return max(int(n) for n in numbers)


def build_entry(next_num: int, title: str, body: str) -> str:
    """构造一条日记条目（带编号 + 时间戳 + 标题 + 正文）。"""
    timestamp = datetime.now().strftime("%Y-%m-%d-%H:%M:%S")
    body = body.rstrip()
    return f"\n{SEPARATOR}\n\n### 第{next_num}条,{timestamp}: {title}\n\n{body}\n"


# ========== 子命令 ==========

def cmd_peek(_: argparse.Namespace) -> int:
    if not DIARY_FILE.exists():
        print(f"0  # 文件不存在: {DIARY_FILE}")
        return 0
    content = read_text_auto(DIARY_FILE)
    num = get_max_entry_number(content)
    print(f"{num}  # {DIARY_FILE}")
    return num


def cmd_commit(args: argparse.Namespace) -> int:
    """读取 .pending-entry.md，追加到正式日记。"""
    if not PENDING_FILE.exists():
        print(f"ERROR: 待办文件不存在: {PENDING_FILE}", file=sys.stderr)
        print("  → 请先用 Write 工具创建 .pending-entry.md（只写正文，不要写编号/时间戳）", file=sys.stderr)
        return 2

    pending_body = read_text_auto(PENDING_FILE).strip()
    if not pending_body:
        print(f"ERROR: 待办文件为空: {PENDING_FILE}", file=sys.stderr)
        return 2

    # 读取或初始化正式日记
    if DIARY_FILE.exists():
        existing = read_text_auto(DIARY_FILE)
    else:
        existing = (
            "# 对话历史日志\n\n"
            "> 本文件由 AI 按 `.trae/rules/10-diary.md` 规则自动追加写入。\n"
            "> 编码：UTF-8（强制）。一个文档最多记录100条对话记录。\n"
            "> 模版参考 `docs/diary/conversation-diary_模版.md`\n\n---\n"
        )

    next_num = get_max_entry_number(existing) + 1
    entry = build_entry(next_num, args.title, pending_body)
    new_content = existing + entry

    write_text_utf8(DIARY_FILE, new_content)

    # 提交成功后清空待办（保留文件，AI 下次直接覆盖即可）
    PENDING_FILE.write_text("", encoding="utf-8")

    print(f"已提交第 {next_num} 条到 {DIARY_FILE}")
    return next_num


def cmd_migrate(_: argparse.Namespace) -> int:
    """一次性编码迁移：检测当前编码 → 统一为 UTF-8 → 备份原文件。"""
    if not DIARY_FILE.exists():
        print(f"ERROR: 正式日记不存在: {DIARY_FILE}", file=sys.stderr)
        return 2

    raw = DIARY_FILE.read_bytes()

    # 探测编码
    detected = None
    for enc in READ_ENCODINGS:
        try:
            raw.decode(enc)
            detected = enc
            break
        except UnicodeDecodeError:
            continue
    if detected is None:
        print("ERROR: 文件无法用 utf-8/utf-8-sig/gb18030 任何编码解码，迁移中止", file=sys.stderr)
        return 3

    print(f"检测到编码: {detected}")
    content = raw.decode(detected)

    if detected == "utf-8":
        print("文件已是 UTF-8，无需迁移")
        return 0

    # 备份原文件
    backup = DIARY_FILE.with_suffix(f".md.bak.{detected}")
    backup.write_bytes(raw)
    print(f"已备份原文件到: {backup}")

    # 写回 UTF-8
    write_text_utf8(DIARY_FILE, content)
    print(f"已迁移为 UTF-8: {DIARY_FILE} ({len(content)} chars)")
    return 0


def cmd_append_legacy(args: argparse.Namespace) -> int:
    """旧版 stdin/--body-file 追加入口（保留向后兼容）。"""
    if not args.title:
        print("ERROR: --append 需要 --title", file=sys.stderr)
        return 2
    body = Path(args.body_file).read_text(encoding="utf-8") if args.body_file else sys.stdin.read()
    if not body.strip():
        print("ERROR: 日记正文为空", file=sys.stderr)
        return 2

    if DIARY_FILE.exists():
        existing = read_text_auto(DIARY_FILE)
    else:
        existing = (
            "# 对话历史日志\n\n"
            "> 本文件由 AI 按 `.trae/rules/10-diary.md` 规则自动追加写入。\n"
            "> 编码：UTF-8（强制）。\n"
            "> 模版参考 `docs/diary/conversation-diary_模版.md`\n\n---\n"
        )
    next_num = get_max_entry_number(existing) + 1
    entry = build_entry(next_num, args.title, body)
    write_text_utf8(DIARY_FILE, existing + entry)
    print(f"已追加第 {next_num} 条到 {DIARY_FILE}")
    return next_num


# ========== 入口 ==========

def main() -> None:
    parser = argparse.ArgumentParser(
        description="对话日记追加工具（v2 — 待办文件工作流）",
        epilog="推荐用法：先 Write .pending-entry.md，再 run `commit`",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_peek = sub.add_parser("peek", help="查看当前最大编号")
    p_peek.set_defaults(func=cmd_peek)

    p_commit = sub.add_parser("commit", help="提交 .pending-entry.md 到正式日记")
    p_commit.add_argument("--title", required=True, help="日记标题")
    p_commit.set_defaults(func=cmd_commit)

    p_migrate = sub.add_parser("migrate", help="一次性编码迁移（旧 GBK → UTF-8）")
    p_migrate.set_defaults(func=cmd_migrate)

    # 向后兼容旧版
    p_append = sub.add_parser("append", help="[已弃用] 用 stdin/--body-file 追加")
    p_append.add_argument("--title", required=True)
    p_append.add_argument("--body-file", default=None)
    p_append.set_defaults(func=cmd_append_legacy)

    # 旧 --peek / --append 顶级 flag 也保留兼容
    if len(sys.argv) > 1 and sys.argv[1] in ("--peek", "--append"):
        legacy = argparse.ArgumentParser()
        if sys.argv[1] == "--peek":
            legacy.add_argument("--peek", action="store_true")
            ns = legacy.parse_args()
            cmd_peek(ns)
            return
        if sys.argv[1] == "--append":
            legacy.add_argument("--append", action="store_true")
            legacy.add_argument("--title", required=True)
            legacy.add_argument("--body-file", default=None)
            ns = legacy.parse_args()
            cmd_append_legacy(ns)
            return

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
