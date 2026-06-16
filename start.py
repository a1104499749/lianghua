#!/usr/bin/env python3
"""
Unified startup script for lianghua quant system.

Usage:
    python start.py                # Production mode: FastAPI only (serves static files)
    python start.py --dev          # Dev mode: FastAPI + Vite dev server (if node_modules exists)
    python start.py --dev --no-vite  # Dev mode but skip Vite
    python start.py --port 8080    # Custom backend port

Auto-setup: If not running inside a virtual environment, the script will
automatically create .venv, install dependencies, and add venv packages to sys.path.
"""
import argparse
import logging
import os
import signal
import subprocess
import sys

# Project root directory
ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.join(ROOT_DIR, "backend")
# V3 SmartWorkspace：前端在项目根 frontend/（V2 残留路径 backend/web/frontend/ 已废除）
# 视觉栈：Tailwind + shadcn/ui + Lightweight Charts v5 + react-resizable-panels v4
# 路由：URL 作为 currentDomain 单一数据源（无 Page 协调器）
FRONTEND_DIR = os.path.join(ROOT_DIR, "frontend")
VENV_DIR = os.path.join(ROOT_DIR, ".venv")
REQUIREMENTS = os.path.join(ROOT_DIR, "requirements.txt")
SETUP_MARKER = os.path.join(VENV_DIR, ".setup-complete")

# ---------------------------------------------------------------------------
# Python 环境自检与自动安装
#
# 本项目唯一硬性前置: Python >= 3.13
# 其余所有依赖自动装进 .venv，用户无需手动操作。
#
# 漏斗式判断流程:
#   1. 当前 Python >= 3.13          → 直接继续
#   2. .venv 已有 Python >= 3.13    → 自动切换
#   3. 系统上有 Python >= 3.13      → 用它创建 .venv → 切换
#   4. 系统上没有 Python >= 3.13    → 自动下载安装 → 创建 .venv → 切换
#   5. 以上全部失败                  → 打印手动安装指引
# ---------------------------------------------------------------------------
_MIN_PY = (3, 13)
_INSTALL_VERSION = "3.13.12"  # 自动安装的版本号


def _venv_py_path():
    """Return the path to .venv's Python executable."""
    if sys.platform == "win32":
        return os.path.join(VENV_DIR, "Scripts", "python.exe")
    return os.path.join(VENV_DIR, "bin", "python")


def _parse_py_version(exe_path):
    """Run `exe_path --version`, return (major, minor) or None."""
    try:
        out = subprocess.check_output(
            [exe_path, "--version"], text=True, timeout=10
        ).strip()
        parts = out.split()[1].split(".")[:2]
        return (int(parts[0]), int(parts[1]))
    except Exception:
        return None


def _scan_system_python():
    """Scan the system for Python >= _MIN_PY.  Returns (label, path) or None."""
    import shutil

    # ── Windows: py launcher ──
    if sys.platform == "win32":
        for v in ("3.13",):
            try:
                r = subprocess.run(
                    ["py", f"-{v}", "-c", "import sys; print(sys.executable)"],
                    capture_output=True, text=True, timeout=5,
                )
                if r.returncode == 0:
                    exe = r.stdout.strip()
                    ver = _parse_py_version(exe)
                    if ver and ver >= _MIN_PY:
                        return (f"py -{v}", exe)
            except Exception:
                pass

    # ── PATH search ──
    for name in ("python3.13", "python3", "python"):
        path = shutil.which(name)
        if path:
            ver = _parse_py_version(path)
            if ver and ver >= _MIN_PY:
                return (name, path)

    # ── Windows: common install paths ──
    if sys.platform == "win32":
        for ver_dir in ("Python313",):
            for base in (
                os.path.expandvars(r"%LOCALAPPDATA%\Programs\Python"),
                os.path.expandvars(r"%PROGRAMFILES%\Python"),
            ):
                if not base:
                    continue
                py = os.path.join(base, ver_dir, "python.exe")
                if os.path.isfile(py):
                    ver = _parse_py_version(py)
                    if ver and ver >= _MIN_PY:
                        return (py, py)

    # ── macOS: common paths ──
    if sys.platform == "darwin":
        for py in (
            "/opt/homebrew/bin/python3.13",
            "/usr/local/bin/python3.13",
            "/Library/Frameworks/Python.framework/Versions/3.13/bin/python3.13",
        ):
            if os.path.isfile(py):
                ver = _parse_py_version(py)
                if ver and ver >= _MIN_PY:
                    return (py, py)

    # ── Linux: common paths ──
    if sys.platform.startswith("linux"):
        for py in ("/usr/bin/python3.13", "/usr/local/bin/python3.13"):
            if os.path.isfile(py):
                ver = _parse_py_version(py)
                if ver and ver >= _MIN_PY:
                    return (py, py)

    return None


def _download_and_install_python():
    """Download and install Python _INSTALL_VERSION.  Returns (label, path) or None."""
    import shutil
    import tempfile
    import urllib.request

    ver = _INSTALL_VERSION
    short = ver.rsplit(".", 1)[0]          # "3.13"
    short_nodot = short.replace(".", "")    # "313"

    # ── Windows ──
    if sys.platform == "win32":
        url = f"https://www.python.org/ftp/python/{ver}/python-{ver}-amd64.exe"
        dest = os.path.join(tempfile.gettempdir(), f"python-{ver}-amd64.exe")

        print(f"[setup] ⬇ 下载 Python {ver} ...")
        print(f"             {url}")

        def _reporthook(count, block_size, total_size):
            done = count * block_size
            pct = min(done * 100 // total_size, 100) if total_size > 0 else 0
            mb_done = done // 1024 // 1024
            mb_total = total_size // 1024 // 1024
            print(f"\r[setup]   {pct}%  ({mb_done}MB / {mb_total}MB)",
                  end="", flush=True)

        try:
            urllib.request.urlretrieve(url, dest, reporthook=_reporthook)
            print()  # newline after progress bar
        except Exception as e:
            print(f"\n[setup] ✘ 下载失败: {e}")
            return None

        print(f"[setup] 🔧 安装 Python {ver} (静默安装，添加到 PATH) ...")
        try:
            subprocess.check_call([
                dest, "/quiet",
                "InstallAllUsers=0",
                "PrependPath=1",
                "Include_pip=1",
                "Include_launcher=1",
            ], timeout=300)
        except Exception as e:
            print(f"[setup] ✘ 安装失败: {e}")
            return None
        finally:
            try:
                os.remove(dest)
            except Exception:
                pass

        # 安装完成后定位可执行文件
        install_path = os.path.expandvars(
            rf"%LOCALAPPDATA%\Programs\Python\{short_nodot}\python.exe"
        )
        if os.path.isfile(install_path):
            print(f"[setup] ✔ Python {ver} 安装成功")
            return (install_path, install_path)

        # 尝试 py launcher
        try:
            r = subprocess.run(
                ["py", f"-{short}", "-c", "import sys; print(sys.executable)"],
                capture_output=True, text=True, timeout=5,
            )
            if r.returncode == 0:
                exe = r.stdout.strip()
                if os.path.isfile(exe):
                    print(f"[setup] ✔ Python {ver} 安装成功")
                    return (f"py -{short}", exe)
        except Exception:
            pass

        print("[setup] ⚠ 安装完成但未找到可执行文件，请重启终端后重试")
        return None

    # ── macOS ──
    if sys.platform == "darwin":
        brew = shutil.which("brew")
        if brew:
            print(f"[setup] 🍺 使用 Homebrew 安装 Python {short} ...")
            try:
                subprocess.check_call([brew, "install", f"python@{short}"], timeout=300)
                for py in ("/opt/homebrew/bin/python3.13",
                           "/usr/local/bin/python3.13"):
                    if os.path.isfile(py):
                        print(f"[setup] ✔ Python {short} 安装成功")
                        return (py, py)
            except Exception as e:
                print(f"[setup] Homebrew 安装失败: {e}")

        url = f"https://www.python.org/ftp/python/{ver}/python-{ver}-macos11.pkg"
        dest = os.path.join(tempfile.gettempdir(), f"python-{ver}-macos11.pkg")
        print(f"[setup] ⬇ 下载 Python {ver} ...")
        try:
            urllib.request.urlretrieve(url, dest)
            print(f"[setup] 🔧 安装 Python {ver} ...")
            subprocess.check_call(
                ["sudo", "installer", "-pkg", dest, "-target", "/"], timeout=300
            )
            py = "/usr/local/bin/python3.13"
            if os.path.isfile(py):
                print(f"[setup] ✔ Python {ver} 安装成功")
                return (py, py)
        except Exception as e:
            print(f"[setup] ✘ 安装失败: {e}")
        finally:
            try:
                os.remove(dest)
            except Exception:
                pass
        return None

    # ── Linux ──
    print(f"[setup] 📦 尝试通过包管理器安装 Python {short} ...")
    for cmd_name, install_cmd in (
        ("apt", ["sudo", "apt", "install", "-y",
                 "python3.13", "python3.13-venv", "python3.13-dev"]),
        ("dnf", ["sudo", "dnf", "install", "-y", "python3.13"]),
    ):
        if shutil.which(cmd_name):
            try:
                if cmd_name == "apt":
                    subprocess.check_call(["sudo", "apt", "update"], timeout=60)
                subprocess.check_call(install_cmd, timeout=300)
                py = "/usr/bin/python3.13"
                if os.path.isfile(py):
                    print(f"[setup] ✔ Python {short} 安装成功")
                    return (py, py)
            except Exception as e:
                print(f"[setup] ✘ {cmd_name} 安装失败: {e}")
    return None


def _ensure_python():
    """漏斗式判断: 确保 Python >= _MIN_PY 可用，自动安装+创建 .venv。"""

    # ── 1. 当前 Python 够用 ──
    if sys.version_info >= _MIN_PY:
        return

    venv_py = _venv_py_path()

    # ── 2. .venv 已有合规 Python → 直接切换 ──
    if os.path.isfile(venv_py):
        ver = _parse_py_version(venv_py)
        if ver and ver >= _MIN_PY:
            print(f"[auto] 当前 Python {sys.version_info.major}.{sys.version_info.minor} 不满足要求，"
                  f"切换到 .venv (Python {ver[0]}.{ver[1]}) ...")
            os.execv(venv_py, [venv_py] + sys.argv)
        else:
            # .venv 的 Python 也太旧，删掉重建
            print(f"[setup] .venv 中的 Python {ver[0]}.{ver[1]} 不满足要求，删除重建 ...")
            import shutil
            shutil.rmtree(VENV_DIR, ignore_errors=True)

    # ── 3. 扫描系统 Python ──
    found = _scan_system_python()
    if found:
        label, py_path = found
        print(f"[setup] 找到系统 Python ≥ 3.13 ({label})，创建 .venv ...")
        subprocess.check_call([py_path, "-m", "venv", VENV_DIR])
        print(f"[setup] .venv 创建成功，切换 ...")
        os.execv(venv_py, [venv_py] + sys.argv)

    # ── 4. 自动下载安装 ──
    print(f"\n{'=' * 60}")
    print(f"  系统未找到 Python >= {_MIN_PY[0]}.{_MIN_PY[1]}")
    print(f"  正在自动下载安装 Python {_INSTALL_VERSION} ...")
    print(f"{'=' * 60}\n")

    result = _download_and_install_python()
    if result:
        label, py_path = result
        print(f"[setup] 使用 Python {_INSTALL_VERSION} 创建 .venv ...")
        subprocess.check_call([py_path, "-m", "venv", VENV_DIR])
        print(f"[setup] .venv 创建成功，切换 ...")
        os.execv(venv_py, [venv_py] + sys.argv)

    # ── 5. 所有尝试失败 ──
    print(
        f"\n{'=' * 60}\n"
        f"  ✘ 自动安装 Python {_INSTALL_VERSION} 失败\n"
        f"{'=' * 60}\n\n"
        f"  Python >= {_MIN_PY[0]}.{_MIN_PY[1]} 是本项目唯一的硬性前置条件。\n"
        f"  安装后所有依赖自动装进 .venv，无需手动操作。\n\n"
        f"  请手动安装:\n"
        f"    Windows: https://www.python.org/downloads/\n"
        f"             安装时勾选 'Add Python to PATH'\n"
        f"    macOS:   brew install python@3.13\n"
        f"    Linux:   sudo apt install python3.13\n\n"
        f"  安装后重新运行:\n"
        f"    python start.py --dev\n"
    )
    sys.exit(1)


# Run the Python environment check
_ensure_python()

# ---------------------------------------------------------------------------
# Auto-setup: ensure .venv exists and deps are installed
# ---------------------------------------------------------------------------

def _venv_site_packages():
    """Return the site-packages path inside .venv."""
    if sys.platform == "win32":
        return os.path.join(VENV_DIR, "Lib", "site-packages")
    return os.path.join(VENV_DIR, "lib", f"python{sys.version_info.major}.{sys.version_info.minor}", "site-packages")


def _venv_python():
    """Return the path to the venv's Python executable."""
    return _venv_py_path()


def _auto_setup():
    """Create .venv and install deps if needed, then add venv site-packages to sys.path.

    Instead of re-launching a new Python process, we inject the venv's
    site-packages into sys.path so the current process can find all deps.
    This avoids the overhead of spawning a second Python interpreter.
    """
    # Fast path: setup already completed, just add site-packages and go
    if os.path.isfile(SETUP_MARKER) and "--setup" not in sys.argv:
        sp = _venv_site_packages()
        if sp not in sys.path:
            sys.path.insert(0, sp)
        return

    need_create = not os.path.isdir(VENV_DIR)

    # Step 1: Create .venv
    if need_create:
        print("[setup] Creating virtual environment (.venv) ...", flush=True)
        # Use sys.executable to ensure the venv matches the current Python.
        # This means whichever python runs start.py will determine the venv version.
        subprocess.check_call([sys.executable, "-m", "venv", VENV_DIR])
        print("[setup] Virtual environment created.")
        # 打印 venv 的实际 Python 版本（避免 3.11 vs 3.13 混用坑）
        venv_ver = subprocess.check_output(
            [os.path.join(VENV_DIR, "Scripts" if sys.platform == "win32" else "bin", "python"),
             "--version"],
            text=True,
        ).strip()
        print(f"[setup] .venv Python: {venv_ver} (executable: {sys.executable})")

    venv_py = _venv_python()

    # Step 1.5: Upgrade pip & install wheel (faster dep resolution & package installation)
    if need_create:
        print("[setup] Upgrading pip & installing wheel ...", flush=True)
        MIRRORS = [
            ("https://pypi.tuna.tsinghua.edu.cn/simple/", "pypi.tuna.tsinghua.edu.cn"),
            ("https://pypi.org/simple/", "pypi.org"),
        ]
        for mirror_url, mirror_host in MIRRORS:
            try:
                subprocess.check_call([
                    venv_py, "-m", "pip", "install",
                    "-i", mirror_url, "--trusted-host", mirror_host,
                    "--upgrade", "pip", "wheel",
                ])
                break
            except subprocess.CalledProcessError:
                continue

    # Step 2: Install Python dependencies (try Chinese mirror first, fallback to pypi.org)
    MIRRORS = [
        ("https://pypi.tuna.tsinghua.edu.cn/simple/", "pypi.tuna.tsinghua.edu.cn"),
        ("https://pypi.org/simple/", "pypi.org"),
    ]
    print("[setup] Installing Python dependencies (this may take a minute on first run) ...", flush=True)
    installed = False
    for mirror_url, mirror_host in MIRRORS:
        try:
            cmd = [
                venv_py, "-m", "pip", "install",
                "-i", mirror_url,
                "--trusted-host", mirror_host,
                "-r", REQUIREMENTS,
            ]
            subprocess.check_call(cmd)
            installed = True
            break
        except subprocess.CalledProcessError:
            print(f"[setup] Mirror {mirror_host} failed, trying next ...")
    if not installed:
        print("[setup] ERROR: All pip mirrors failed. Check your network connection.")
        sys.exit(1)
    print("[setup] Python dependencies installed.")

    # Step 3: Install frontend dependencies (dev mode only)
    if "--dev" in sys.argv and "--no-vite" not in sys.argv:
        if not os.path.isdir(os.path.join(FRONTEND_DIR, "node_modules")):
            pnpm_cmd = "pnpm.cmd" if sys.platform == "win32" else "pnpm"
            print("[setup] Installing frontend dependencies (pnpm install, this may take a minute) ...", flush=True)
            subprocess.check_call([pnpm_cmd, "install"], cwd=FRONTEND_DIR)
            print("[setup] Frontend dependencies installed.")

    # Step 4: Add venv site-packages to sys.path and mark setup complete
    sp = _venv_site_packages()
    if sp not in sys.path:
        sys.path.insert(0, sp)

    # Write marker so subsequent runs skip all checks
    with open(SETUP_MARKER, "w") as f:
        f.write("ok")


# Run auto-setup before anything else
_auto_setup()

# backend/ 加入 sys.path，使得 config / core / strategies 等包可以被直接 import
sys.path.insert(0, BACKEND_DIR)

logger = logging.getLogger("start")

# ---------------------------------------------------------------------------
# Vite helpers
# ---------------------------------------------------------------------------

VITE_PORT = 3000


def _kill_port(port: int):
    """Kill any process listening on *port* (best-effort, Windows + Unix)."""
    try:
        if sys.platform == "win32":
            result = subprocess.run(
                ["netstat", "-ano"], capture_output=True, text=True, timeout=5
            )
            killed: set[str] = set()
            for line in result.stdout.splitlines():
                if f":{port}" in line and "LISTENING" in line:
                    pid = line.strip().split()[-1]
                    if pid.isdigit() and int(pid) > 0 and pid not in killed:
                        try:
                            os.kill(int(pid), 9)
                            killed.add(pid)
                            logger.info("Killed stale process (PID %s) on port %d", pid, port)
                        except OSError:
                            pass
        else:
            # Unix: use fuser or lsof
            result = subprocess.run(
                ["fuser", f"{port}/tcp"], capture_output=True, text=True, timeout=5
            )
            if result.stdout.strip():
                for pid in result.stdout.split():
                    pid = pid.strip().rstrip(",")
                    if pid.isdigit():
                        try:
                            os.kill(int(pid), 9)
                            logger.info("Killed stale process (PID %s) on port %d", pid, port)
                        except OSError:
                            pass
    except Exception:
        pass  # non-critical, don't block startup


def _vite_available():
    """Check whether the Vite frontend project has been installed."""
    return os.path.isdir(os.path.join(FRONTEND_DIR, "node_modules"))


def _start_vite():
    """Launch the Vite dev server as a subprocess and return the Popen object."""
    pnpm_cmd = "pnpm.cmd" if sys.platform == "win32" else "pnpm"
    proc = subprocess.Popen(
        [pnpm_cmd, "run", "dev"],
        cwd=FRONTEND_DIR,
        # Let Vite inherit our stdout so its URL banner is visible.
        stdout=sys.stdout,
        stderr=sys.stderr,
    )
    return proc


# ---------------------------------------------------------------------------
# Analytics toolchain initialization
# ---------------------------------------------------------------------------

def _init_analytics_toolchain():
    """Initialize DuckDB analytics engine and vectorbt screener.

    These are optional components. If unavailable, the system still starts
    normally but with degraded analytics performance (falls back to SQLite).

    v2 DDD 路径:
    - DuckDB analytics:  ``backend.shared.infrastructure.database``
    - vectorbt screener: ``backend.domains.backtest.research`` (v2 仅提供
      ``_check_vectorbt()`` 能力检测；``VectorBTScreener`` 类未在 v2 实现，
      因此本步骤仅做依赖探针，命中后即 SKIP)
    """
    # DuckDB 分析引擎（v2 共享基础层）
    try:
        from backend.shared.infrastructure.database import get_analytics_db
        adb = get_analytics_db()
        health = adb.health_check()
        if health.get("available"):
            rows = health.get("tables_accessible", 0)
            logger.info(
                "DuckDB analytics: ready (v%s, %s rows accessible)",
                health.get("version", "?"), rows,
            )
            print(f"  [OK] DuckDB analytics engine v{health.get('version', '?')} ({rows} rows)")
        else:
            logger.warning("DuckDB analytics: unavailable (%s)", health.get("error", "unknown"))
            print("  [SKIP] DuckDB analytics: unavailable, using SQLite fallback")
    except Exception as e:
        logger.warning("DuckDB analytics init failed: %s", e)
        print(f"  [SKIP] DuckDB analytics: {e}")

    # vectorbt 向量化回测（v2 暂未实现 VectorBTScreener 类，仅做依赖探测）
    try:
        from backend.domains.backtest.research import _check_vectorbt
        if not _check_vectorbt():
            logger.info("vectorbt screener: dependency not installed (optional)")
            print("  [SKIP] vectorbt screener: not installed (optional)")
        else:
            logger.info("vectorbt screener: dependency present, v2 VectorBTScreener not implemented yet")
            print("  [SKIP] vectorbt screener: v2 暂未实现，事件驱动回测走 domains/strategy/strategies")
    except Exception as e:
        logger.warning("vectorbt screener probe failed: %s", e)
        print(f"  [SKIP] vectorbt screener: {e}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Start the lianghua FastAPI backend (and optionally the Vite dev server)."
    )
    parser.add_argument(
        "--dev",
        action="store_true",
        help="Enable development mode (auto-starts Vite if node_modules exists).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help="Backend listen port (default: from config.py, usually 5023).",
    )
    parser.add_argument(
        "--no-vite",
        action="store_true",
        help="Skip the Vite dev server even in --dev mode.",
    )
    parser.add_argument(
        "--setup",
        action="store_true",
        help="Force re-run dependency setup (use after changing requirements.txt).",
    )
    args = parser.parse_args()

    # ---- Logging ---------------------------------------------------------
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    )
    # Suppress noisy futu SDK internal logs (connection retries, etc.)
    logging.getLogger("futu").setLevel(logging.CRITICAL)
    # v1.1: 静默 werkzeug 访问日志（开发期干扰太强，每秒数十条 GET/200）
    # 生产环境推荐使用 gunicorn/access log；开发环境直接关闭
    # 用户研究主流做法（Flask/Django/FastAPI 均为 WARNING 及以上）
    logging.getLogger("werkzeug").setLevel(logging.WARNING)

    # ---- Phase 1: Load config (fast) ------------------------------------
    print(f"[{__import__('datetime').datetime.now().strftime('%H:%M:%S')}] Phase 1/4: Loading config...")
    from config import WEB_HOST, WEB_PORT

    port = args.port if args.port is not None else WEB_PORT

    # ---- Phase 1.5: Export OpenAPI spec (FastAPI + orval workflow) ----
    # 在 --dev 模式下，自动导出 OpenAPI 规范到 frontend/ 目录，
    # 并运行 orval 生成 TypeScript 类型 + React Query Hooks。
    # 这样前端代码可以自动同步后端变更。
    if args.dev and not args.no_vite and _vite_available():
        print(f"[{__import__('datetime').datetime.now().strftime('%H:%M:%S')}] Phase 1.5/4: Exporting OpenAPI spec & running orval...")
        try:
            from scripts.export_openapi import export as export_openapi
            export_openapi()  # 默认输出到 frontend/openapi-spec.json
        except Exception as e:
            logger.warning("OpenAPI export failed: %s (前端类型可能未更新)", e)

        # 运行 orval（仅在 node_modules 存在时）
        pnpm_cmd = "pnpm.cmd" if sys.platform == "win32" else "pnpm"
        try:
            subprocess.run(
                [pnpm_cmd, "run", "orval"],
                cwd=FRONTEND_DIR,
                check=True,
                capture_output=True,
            )
            logger.info("✓ orval: TypeScript 类型 + React Query Hooks 已生成")
        except subprocess.CalledProcessError as e:
            logger.warning(
                "orval 生成失败 (exit %d): %s (前端类型可能过期)",
                e.returncode,
                e.stderr.decode("utf-8", errors="ignore")[:500] if e.stderr else "",
            )
        except FileNotFoundError:
            logger.warning("pnpm 未找到，跳过 orval 生成")
    else:
        # 即使非 --dev 模式，也导出 OpenAPI 规范（不运行 orval，节省时间）
        try:
            from scripts.export_openapi import export as export_openapi
            export_openapi()
        except Exception as e:
            logger.debug("OpenAPI export skipped: %s", e)

    # ---- Phase 2: Prepare backend (slow ~1.5s) -------------------------
    print(f"[{__import__('datetime').datetime.now().strftime('%H:%M:%S')}] Phase 2/4: Preparing FastAPI backend (may take 1-2s)...")
    _kill_port(port)  # Kill any process using the target port

    # ---- Phase 2.5: Initialize analytics toolchain (non-blocking) ---------
    # DuckDB 分析引擎 + vectorbt 向量化回测 — 可选组件，不影响核心功能
    print(f"[{__import__('datetime').datetime.now().strftime('%H:%M:%S')}] Phase 2.5/4: Initializing analytics toolchain...")
    _init_analytics_toolchain()

    # ---- Phase 3: Load strategy registry (fast if lazy-loaded) ------------
    print(f"[{__import__('datetime').datetime.now().strftime('%H:%M:%S')}] Phase 3/4: Loading strategy registry...")
    from backend.domains.strategy.registry import registry
    
    # Start strategy discovery in background (non-blocking)
    import threading
    def _discover_strategies():
        registry.auto_discover()
        logger.info("Strategy registry: %s", registry)
    
    if not hasattr(registry, '_discovered'):
        thread = threading.Thread(target=_discover_strategies, daemon=True)
        thread.start()
        logger.info("Strategy discovery started in background thread")
    else:
        logger.info("Strategy registry already discovered: %s", registry)

    # ---- Phase 4: Start Vite (if needed) ------------------------------
    print(f"[{__import__('datetime').datetime.now().strftime('%H:%M:%S')}] Phase 4/4: Starting Vite (if needed)...")
    
    start_vite = False
    if args.dev and not args.no_vite:
        if _vite_available():
            start_vite = True
            logger.info("Vite frontend detected at %s", FRONTEND_DIR)
        else:
            logger.warning(
                "--dev requested but %s/node_modules not found. "
                "Run 'pnpm install' in frontend/ first, or use --no-vite.",
                FRONTEND_DIR,
            )

    # ---- Start Vite subprocess -------------------------------------------
    vite_proc = None
    if start_vite:
        _kill_port(VITE_PORT)  # Kill any process using Vite port
        logger.info("Starting Vite dev server on port %d ...", VITE_PORT)
        vite_proc = _start_vite()

    # ---- Graceful shutdown on Ctrl+C / SIGTERM ---------------------------
    def _shutdown(signum, frame):
        print()  # newline after ^C
        logger.info("Shutting down ...")
        if vite_proc and vite_proc.poll() is None:
            logger.info("Stopping Vite dev server (pid=%s) ...", vite_proc.pid)
            vite_proc.terminate()
            try:
                vite_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                vite_proc.kill()
        logger.info("Goodbye.")
        sys.exit(0)

    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)

    # ---- Print service URLs ----------------------------------------------
    print()
    print("=" * 60)
    print(f"  FastAPI backend : http://{WEB_HOST}:{port}")
    if vite_proc:
        print(f"  Vite dev      : http://localhost:{VITE_PORT}")
        print(f"  (Vite proxies /api and /ws to FastAPI on port {port})")
    else:
        print(f"  Static React  : http://{WEB_HOST}:{port}/react/")
    print("=" * 60)
    print()
    print(f"  [READY] FastAPI 已绑定 http://{WEB_HOST}:{port}，按 Ctrl+C 停止")
    print(f"  [HINT]  健康检查: curl http://{WEB_HOST}:{port}/api/v1/meta/health")
    print(f"  [HINT]  Swagger UI: http://{WEB_HOST}:{port}/docs")
    print(f"  [HINT]  OpenAPI 规范: http://{WEB_HOST}:{port}/openapi.json")
    print()

    # ---- Run uvicorn in the main thread ------------------------------------
    # FastAPI 包装入口: backend/presentation/main.py（v2 DDD）
    # 用 uvicorn 启动 FastAPI（替代 Flask dev server，支持 ASGI）
    try:
        import uvicorn
        uvicorn.run(
            "backend.presentation.main:app",
            host=WEB_HOST,
            port=port,
            log_level="info",
            access_log=False,  # 避免重复日志（uvicorn 自带 access log）
        )
    finally:
        # If uvicorn exits normally (unlikely) make sure Vite is cleaned up too.
        if vite_proc and vite_proc.poll() is None:
            vite_proc.terminate()
            vite_proc.wait(timeout=5)


if __name__ == "__main__":
    main()
