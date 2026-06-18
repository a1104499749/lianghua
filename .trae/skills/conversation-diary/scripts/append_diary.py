#!/usr/bin/env python3
"""对话日记追加脚本

功能：
1. --peek：查看当前最大编号
2. --append：从 stdin 读取条目内容，自动编号并追加到文件末尾

用法：
    # 查看当前最大编号
    python append_diary.py --peek

    # 从 stdin 追加一条日记（自动加编号和时间戳）
    echo "条目正文内容" | python append_diary.py --append --title "对话标题"

    # 从文件追加
    python append_diary.py --append --title "对话标题" --body-file /tmp/entry.md
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from datetime import datetime
from pathlib import Path

# 项目根目录（.trae/skills/conversation-diary/scripts/ → 上溯 4 层）
PROJECT_ROOT = Path(__file__).resolve().parents[4]
DIARY_FILE = PROJECT_ROOT / "docs" / "diary" / "conversation-diary1.md"

# 匹配 "### 第N条" 标题
ENTRY_PATTERN = re.compile(r"^###\s*第(\d+)条", re.MULTILINE)


def get_max_entry_number(content: str) -> int:
    """从文件内容中提取最大条目编号，无条目返回 0"""
    numbers = ENTRY_PATTERN.findall(content)
    if not numbers:
        return 0
    return max(int(n) for n in numbers)


def peek() -> int:
    """查看当前最大编号"""
    if not DIARY_FILE.exists():
        print(f"0  # 文件不存在: {DIARY_FILE}")
        return 0
    content = DIARY_FILE.read_text(encoding="utf-8")
    num = get_max_entry_number(content)
    print(f"{num}  # {DIARY_FILE}")
    return num


def append(title: str, body: str) -> int:
    """追加一条日记，返回新编号"""
    # 确保目录存在
    DIARY_FILE.parent.mkdir(parents=True, exist_ok=True)

    # 读取现有内容获取编号
    if DIARY_FILE.exists():
        content = DIARY_FILE.read_text(encoding="utf-8")
        next_num = get_max_entry_number(content) + 1
    else:
        content = ""
        next_num = 1
        # 创建文件头部
        content = (
            "# 对话历史日志\n\n"
            "> 本文件由 AI 按 `.trae/rules/10-diary.md` 规则自动追加写入。\n"
            "> 一个文档最多记录100条对话记录。\n"
            "> 模版参考 `docs\\diary\\conversation-diary_模版.md`\n\n---\n"
        )
        DIARY_FILE.write_text(content, encoding="utf-8")

    # 生成时间戳（Asia/Shanghai）
    timestamp = datetime.now().strftime("%Y-%m-%d-%H:%M:%S")

    # 构造条目
    entry = f"\n### 第{next_num}条,{timestamp}: {title}\n\n{body}\n"

    # 追加到文件末尾
    with open(DIARY_FILE, "a", encoding="utf-8") as f:
        f.write(entry)

    print(f"已追加第 {next_num} 条到 {DIARY_FILE}")
    return next_num


def main():
    parser = argparse.ArgumentParser(description="对话日记追加工具")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--peek", action="store_true", help="查看当前最大编号")
    group.add_argument("--append", action="store_true", help="追加一条日记")
    parser.add_argument("--title", type=str, help="日记标题（--append 时必填）")
    parser.add_argument(
        "--body-file",
        type=str,
        default=None,
        help="日记正文文件路径（默认从 stdin 读取）",
    )

    args = parser.parse_args()

    if args.peek:
        peek()
        return

    if args.append:
        if not args.title:
            parser.error("--append 需要 --title 参数")

        if args.body_file:
            body = Path(args.body_file).read_text(encoding="utf-8")
        else:
            body = sys.stdin.read()

        if not body.strip():
            parser.error("日记正文为空")

        append(args.title, body)


if __name__ == "__main__":
    main()
