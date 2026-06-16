"""清理 __pycache__ 中特定 Python 版本的 cpython-{ver} 子目录."""
import os
import shutil
import sys
from pathlib import Path

target = sys.argv[1] if len(sys.argv) > 1 else "3.11"
SKIP_DIRS = {".venv", "node_modules", ".git", "_deprecated", ".venv-cpython-311"}


def walk_all(root_path: str):
    """不跳过 __pycache__，但跳过 SKIP_DIRS."""
    for root, dirs, files in os.walk(root_path):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        yield root, dirs, files


removed_dirs = 0
removed_files = 0
size_freed = 0
remaining_313 = 0

for root, dirs, files in walk_all("."):
    for d in list(dirs):
        if d != "__pycache__":
            continue
        pycache = Path(root) / d
        for f in os.listdir(pycache):
            fp = pycache / f
            # 匹配 cpython-311 / cpython-311.opt-1 / opt-311 / opt-3.11 等
            # 注意：cpython tag 实际是 "311"（不是 "3.11"），如 cpython-311.pyc
            is_legacy = (
                f"cpython-{target.replace('.', '')}" in f
                or f"opt-{target.replace('.', '')}" in f
            )
            if is_legacy:
                if fp.is_dir():
                    sz = sum(p.stat().st_size for p in fp.rglob("*") if p.is_file())
                    size_freed += sz
                    shutil.rmtree(fp)
                    removed_dirs += 1
                else:
                    size_freed += fp.stat().st_size
                    fp.unlink()
                    removed_files += 1
            elif f"cpython-313" in f or "opt-313" in f:
                remaining_313 += 1
        # 如果 __pycache__ 目录已空，删除
        if not os.listdir(pycache):
            try:
                os.rmdir(pycache)
                removed_dirs += 1
            except OSError:
                pass

print(f"目标版本: cpython-{target}*")
print(f"删除: {removed_dirs} dirs + {removed_files} files")
print(f"释放: {size_freed/1024:.1f} KB")
print(f"保留: {remaining_313} cpython-313 缓存（活跃）")
