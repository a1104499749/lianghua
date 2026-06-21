#!/usr/bin/env python3
"""
Unified startup script for lianghua quant system.

Usage:
    python start.py                # Production mode: FastAPI only (serves static files)
    python start.py --dev          # Dev mode: FastAPI + Vite dev server
    python start.py --dev --no-vite  # Dev mode but skip Vite
    python start.py --port 8080    # Custom backend port
    python start.py --setup        # Force re-run dependency setup

Auto-setup: If not running inside a virtual environment, the script will
automatically create .venv, install dependencies, and add venv packages to sys.path.
"""
import argparse
import hashlib
import json
import logging
import os
import signal
import subprocess
import sys
from datetime import datetime
from pathlib import Path

# 避免在系统 Python 目录写入 __pycache__（Windows 沙箱 / 无写权限场景）
# 注意：环境变量在解释器启动后才设置时不会生效，因此同时设置运行时开关 sys.dont_write_bytecode
os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
sys.dont_write_bytecode = True

# Project root directory
ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.join(ROOT_DIR, "backend")
FRONTEND_DIR = os.path.join(ROOT_DIR, "frontend")
VENV_DIR = os.path.join(ROOT_DIR, ".venv")
REQUIREMENTS = os.path.join(ROOT_DIR, "requirements.txt")
SETUP_MARKER = os.path.join(VENV_DIR, ".setup-complete")
SETUP_STATE = os.path.join(VENV_DIR, ".setup-state.json")

# ---------------------------------------------------------------------------
# Python 环境自检与自动安装
# ---------------------------------------------------------------------------
_MIN_PY = (3, 13)
_INSTALL_VERSION = "3.13.12"

MIRRORS = [
    ("https://pypi.tuna.tsinghua.edu.cn/simple/", "pypi.tuna.tsinghua.edu.cn"),
    ("https://pypi.org/simple/", "pypi.org"),
]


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

    # Windows: py launcher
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

    # PATH search
    for name in ("python3.13", "python3", "python"):
        path = shutil.which(name)
        if path:
            ver = _parse_py_version(path)
            if ver and ver >= _MIN_PY:
                return (name, path)

    # Windows: common install paths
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

    # macOS: common paths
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

    # Linux: common paths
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
    short = ver.rsplit(".", 1)[0]
    short_nodot = short.replace(".", "")

    if sys.platform == "win32":
        url = f"https://www.python.org/ftp/python/{ver}/python-{ver}-amd64.exe"
        dest = os.path.join(tempfile.gettempdir(), f"python-{ver}-amd64.exe")

        print(f"[setup] Downloading Python {ver} ...")
        print(f"             {url}")

        def _reporthook(count, block_size, total_size):
            done = count * block_size
            pct = min(done * 100 // total_size, 100) if total_size > 0 else 0
            mb_done = done // 1024 // 1024
            mb_total = total_size // 1024 // 1024
            print(f"\r[setup]   {pct}%  ({mb_done}MB / {mb_total}MB)", end="", flush=True)

        try:
            urllib.request.urlretrieve(url, dest, reporthook=_reporthook)
            print()
        except Exception as e:
            print(f"\n[setup] Download failed: {e}")
            return None

        print(f"[setup] Installing Python {ver} (silent install, add to PATH) ...")
        try:
            subprocess.check_call([
                dest, "/quiet",
                "InstallAllUsers=0",
                "PrependPath=1",
                "Include_pip=1",
                "Include_launcher=1",
            ], timeout=300)
        except Exception as e:
            print(f"[setup] Install failed: {e}")
            return None
        finally:
            try:
                os.remove(dest)
            except Exception:
                pass

        install_path = os.path.expandvars(
            rf"%LOCALAPPDATA%\Programs\Python\{short_nodot}\python.exe"
        )
        if os.path.isfile(install_path):
            print(f"[setup] Python {ver} installed successfully")
            return (install_path, install_path)

        try:
            r = subprocess.run(
                ["py", f"-{short}", "-c", "import sys; print(sys.executable)"],
                capture_output=True, text=True, timeout=5,
            )
            if r.returncode == 0:
                exe = r.stdout.strip()
                if os.path.isfile(exe):
                    print(f"[setup] Python {ver} installed successfully")
                    return (f"py -{short}", exe)
        except Exception:
            pass

        print("[setup] Install completed but executable not found, please restart terminal and retry")
        return None

    if sys.platform == "darwin":
        brew = shutil.which("brew")
        if brew:
            print(f"[setup] Installing Python {short} via Homebrew ...")
            try:
                subprocess.check_call([brew, "install", f"python@{short}"], timeout=300)
                for py in ("/opt/homebrew/bin/python3.13", "/usr/local/bin/python3.13"):
                    if os.path.isfile(py):
                        print(f"[setup] Python {short} installed successfully")
                        return (py, py)
            except Exception as e:
                print(f"[setup] Homebrew install failed: {e}")

        url = f"https://www.python.org/ftp/python/{ver}/python-{ver}-macos11.pkg"
        dest = os.path.join(tempfile.gettempdir(), f"python-{ver}-macos11.pkg")
        print(f"[setup] Downloading Python {ver} ...")
        try:
            urllib.request.urlretrieve(url, dest)
            print(f"[setup] Installing Python {ver} ...")
            subprocess.check_call(
                ["sudo", "installer", "-pkg", dest, "-target", "/"], timeout=300
            )
            py = "/usr/local/bin/python3.13"
            if os.path.isfile(py):
                print(f"[setup] Python {ver} installed successfully")
                return (py, py)
        except Exception as e:
            print(f"[setup] Install failed: {e}")
        finally:
            try:
                os.remove(dest)
            except Exception:
                pass
        return None

    print(f"[setup] Trying to install Python {short} via package manager ...")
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
                    print(f"[setup] Python {short} installed successfully")
                    return (py, py)
            except Exception as e:
                print(f"[setup] {cmd_name} install failed: {e}")
    return None


def _ensure_python():
    """Ensure Python >= _MIN_PY is available; auto-install + create .venv if needed."""
    if sys.version_info >= _MIN_PY:
        return

    venv_py = _venv_py_path()

    if os.path.isfile(venv_py):
        ver = _parse_py_version(venv_py)
        if ver and ver >= _MIN_PY:
            print(f"[auto] Current Python {sys.version_info.major}.{sys.version_info.minor} is too old, "
                  f"switching to .venv (Python {ver[0]}.{ver[1]}) ...")
            os.execv(venv_py, [venv_py] + sys.argv)
        else:
            print(f"[setup] .venv Python {ver[0]}.{ver[1]} is too old, rebuilding ...")
            import shutil
            shutil.rmtree(VENV_DIR, ignore_errors=True)

    found = _scan_system_python()
    if found:
        label, py_path = found
        print(f"[setup] Found system Python >= 3.13 ({label}), creating .venv ...")
        subprocess.check_call([py_path, "-m", "venv", VENV_DIR])
        print("[setup] .venv created, switching ...")
        os.execv(venv_py, [venv_py] + sys.argv)

    print(f"\n{'=' * 60}")
    print(f"  System Python >= {_MIN_PY[0]}.{_MIN_PY[1]} not found")
    print(f"  Automatically downloading and installing Python {_INSTALL_VERSION} ...")
    print(f"{'=' * 60}\n")

    result = _download_and_install_python()
    if result:
        label, py_path = result
        print(f"[setup] Creating .venv with Python {_INSTALL_VERSION} ...")
        subprocess.check_call([py_path, "-m", "venv", VENV_DIR])
        print("[setup] .venv created, switching ...")
        os.execv(venv_py, [venv_py] + sys.argv)

    print(
        f"\n{'=' * 60}\n"
        f"  Failed to automatically install Python {_INSTALL_VERSION}\n"
        f"{'=' * 60}\n\n"
        f"  Python >= {_MIN_PY[0]}.{_MIN_PY[1]} is the only hard prerequisite.\n"
        f"  After installation, all dependencies are auto-installed into .venv.\n\n"
        f"  Please install manually:\n"
        f"    Windows: https://www.python.org/downloads/\n"
        f"             Check 'Add Python to PATH' during installation\n"
        f"    macOS:   brew install python@3.13\n"
        f"    Linux:   sudo apt install python3.13\n\n"
        f"  Then re-run:\n"
        f"    python start.py --dev\n"
    )
    sys.exit(1)


_ensure_python()


def _ensure_in_venv():
    """If a valid .venv exists but we are running outside it, switch into it.

    This aligns with industry practice: use the project's isolated virtualenv
    for subsequent starts, avoiding accidental system-site-package pollution.
    """
    venv_py = _venv_py_path()
    if not os.path.isfile(venv_py):
        return
    if os.path.samefile(venv_py, sys.executable):
        return
    try:
        ver = _parse_py_version(venv_py)
        if ver and ver >= _MIN_PY:
            print(f"[auto] Switching into project .venv (Python {ver[0]}.{ver[1]}) ...", flush=True)
            os.execv(venv_py, [venv_py] + sys.argv)
    except Exception:
        pass


_ensure_in_venv()

# ---------------------------------------------------------------------------
# Auto-setup: ensure .venv exists and deps are installed
# ---------------------------------------------------------------------------


def _file_hash(path):
    """Return a short SHA-256 hash of a file (empty string if missing)."""
    if not os.path.isfile(path):
        return ""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def _load_state():
    """Load the persisted setup state from .venv/.setup-state.json."""
    if os.path.isfile(SETUP_STATE):
        try:
            with open(SETUP_STATE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def _save_state(state):
    """Persist the setup state to .venv/.setup-state.json."""
    os.makedirs(os.path.dirname(SETUP_STATE), exist_ok=True)
    with open(SETUP_STATE, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)


def _venv_site_packages():
    """Return the site-packages path inside .venv."""
    if sys.platform == "win32":
        return os.path.join(VENV_DIR, "Lib", "site-packages")
    return os.path.join(VENV_DIR, "lib", f"python{sys.version_info.major}.{sys.version_info.minor}", "site-packages")


def _venv_python():
    """Return the path to the venv's Python executable."""
    return _venv_py_path()


def _which_any(names):
    """Return the first available executable from a list of candidate names."""
    import shutil
    for name in names:
        path = shutil.which(name)
        if path:
            return path
    return None


def _install_frontend_deps():
    """Install frontend dependencies (pnpm preferred, npm fallback).

    Returns True on success, False on failure.  Failure is non-fatal:
    the backend will still start and a clear warning is printed.
    """
    print("[setup] Installing frontend dependencies (this may take a minute) ...", flush=True)

    strategies = []

    # 优先 pnpm；但 Windows 上常有 pnpm 缺失，因此 npm 降级必须可靠
    pnpm_path = _which_any(["pnpm", "pnpm.cmd"])
    if pnpm_path:
        has_lock = os.path.isfile(os.path.join(FRONTEND_DIR, "pnpm-lock.yaml"))
        if has_lock:
            strategies.append((
                [pnpm_path, "install", "--frozen-lockfile", "--prefer-offline"],
                "pnpm frozen-lockfile",
            ))
        strategies.append((
            [pnpm_path, "install", "--prefer-offline"],
            "pnpm install",
        ))

    npm_path = _which_any(["npm", "npm.cmd"])
    if npm_path:
        # --legacy-peer-deps 解决 React 18 / Radix / framer-motion 等 peer 冲突
        # --no-audit/--no-fund 避免首次安装时输出过多、节省时间
        strategies.append((
            [npm_path, "install", "--legacy-peer-deps", "--no-progress", "--no-audit", "--no-fund"],
            "npm install --legacy-peer-deps",
        ))
        strategies.append((
            [npm_path, "install", "--legacy-peer-deps"],
            "npm install --legacy-peer-deps (with progress)",
        ))
        strategies.append((
            [npm_path, "install", "--force", "--no-audit", "--no-fund"],
            "npm install --force",
        ))

    if not strategies:
        print("[setup] WARN: pnpm/npm not found, skipping frontend dependency install.", flush=True)
        print("[setup]        Dev mode UI may fail to load. Install Node.js + pnpm/npm first.", flush=True)
        return False

    for args, label in strategies:
        print(f"[setup] Trying {label} ...", flush=True)
        try:
            subprocess.check_call(args, cwd=FRONTEND_DIR)
            print(f"[setup] Frontend dependencies installed via {label}.")
            return True
        except subprocess.CalledProcessError as e:
            print(f"[setup] {label} failed (exit {e.returncode}), trying next ...", flush=True)
        except FileNotFoundError:
            print(f"[setup] {label} executable not found, trying next ...", flush=True)
        except Exception as e:
            print(f"[setup] {label} error: {e}, trying next ...", flush=True)

    print("[setup] WARN: All frontend dependency install attempts failed.", flush=True)
    print("[setup]        Try manually: cd frontend && npm install --legacy-peer-deps", flush=True)
    return False


def _auto_setup(dev_mode: bool, force_setup: bool):
    """Create .venv and install deps if needed, then add venv site-packages to sys.path.

    Uses checksums to skip already-completed steps on subsequent runs:
    - requirements.txt hash -> decide whether to reinstall Python deps
    - frontend/package.json hash + node_modules existence -> decide whether to reinstall frontend deps
    """
    state = _load_state()
    py_hash = _file_hash(REQUIREMENTS)
    pkg_hash = _file_hash(os.path.join(FRONTEND_DIR, "package.json"))
    node_modules_exists = os.path.isdir(os.path.join(FRONTEND_DIR, "node_modules"))

    venv_py = _venv_python()
    venv_exists = os.path.isdir(VENV_DIR) and os.path.isfile(venv_py)
    venv_version_ok = venv_exists and _parse_py_version(venv_py) >= _MIN_PY

    need_setup = False
    reason = ""

    if force_setup:
        need_setup = True
        reason = "--setup requested"
    elif not venv_version_ok:
        need_setup = True
        reason = ".venv missing or Python version outdated"
    elif state.get("py_deps_hash") != py_hash:
        need_setup = True
        reason = "requirements.txt changed"
    elif dev_mode and (not node_modules_exists or state.get("pkg_hash") != pkg_hash):
        need_setup = True
        reason = "frontend dependencies missing or package.json changed"

    if not need_setup:
        print("[setup] Environment ready (use --setup to force refresh).", flush=True)
        sp = _venv_site_packages()
        if sp not in sys.path:
            sys.path.insert(0, sp)
        return

    print(f"[setup] Setup needed: {reason}", flush=True)

    # Step 1: Create/recreate venv if needed
    if not venv_version_ok:
        if os.path.isdir(VENV_DIR):
            import shutil
            print("[setup] Removing outdated .venv ...", flush=True)
            shutil.rmtree(VENV_DIR, ignore_errors=True)
        print("[setup] Creating virtual environment (.venv) ...", flush=True)
        subprocess.check_call([sys.executable, "-m", "venv", VENV_DIR])
        print("[setup] Virtual environment created.")
        venv_ver = subprocess.check_output([venv_py, "--version"], text=True).strip()
        print(f"[setup] .venv Python: {venv_ver}")

    # Step 2: Ensure pip is recent enough and wheel is available
    print("[setup] Ensuring pip & wheel are available ...", flush=True)
    pip_ok = False
    for mirror_url, mirror_host in MIRRORS:
        try:
            # 先装 wheel（不触及 pip 自身，避免 Windows 上 pip 自升级的路径占用问题）
            subprocess.check_call([
                venv_py, "-m", "pip", "install",
                "-i", mirror_url, "--trusted-host", mirror_host,
                "--disable-pip-version-check",
                "wheel",
            ])
            # 仅在 pip 明显过旧时尝试升级；升级失败不影响后续
            try:
                subprocess.check_call([
                    venv_py, "-m", "pip", "install",
                    "-i", mirror_url, "--trusted-host", mirror_host,
                    "--disable-pip-version-check",
                    "--upgrade", "pip",
                ])
            except Exception as e:
                print(f"[setup] pip upgrade skipped: {e}", flush=True)
            pip_ok = True
            break
        except subprocess.CalledProcessError:
            continue
        except Exception as e:
            print(f"[setup] pip/wheel install error on {mirror_host}: {e}", flush=True)
            continue
    if not pip_ok:
        print("[setup] WARN: pip/wheel install failed on all mirrors, continuing anyway ...", flush=True)

    # Step 3: Install Python dependencies
    print("[setup] Installing Python dependencies (this may take a minute on first run) ...", flush=True)
    installed = False
    for mirror_url, mirror_host in MIRRORS:
        try:
            subprocess.check_call([
                venv_py, "-m", "pip", "install",
                "-i", mirror_url, "--trusted-host", mirror_host,
                "--disable-pip-version-check",
                "--no-warn-script-location",
                "-r", REQUIREMENTS,
            ])
            installed = True
            break
        except subprocess.CalledProcessError:
            print(f"[setup] Mirror {mirror_host} failed, trying next ...")
    if not installed:
        print("[setup] ERROR: All pip mirrors failed. Check your network connection.")
        sys.exit(1)
    print("[setup] Python dependencies installed.")

    # Step 4: Install frontend dependencies in dev mode
    frontend_ok = True
    if dev_mode:
        frontend_ok = _install_frontend_deps()
    else:
        print("[setup] Production mode: skipping frontend dependency install.", flush=True)

    # Step 5: Inject venv site-packages into current process
    sp = _venv_site_packages()
    if sp not in sys.path:
        sys.path.insert(0, sp)

    # Step 6: Persist state
    state.update({
        "py_deps_hash": py_hash,
        "pkg_hash": pkg_hash,
        "frontend_installed": frontend_ok and os.path.isdir(os.path.join(FRONTEND_DIR, "node_modules")),
        "setup_at": datetime.now().isoformat(),
    })
    _save_state(state)
    with open(SETUP_MARKER, "w") as f:
        f.write("ok")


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
                            logging.getLogger("start").info("Killed stale process (PID %s) on port %d", pid, port)
                        except OSError:
                            pass
        else:
            result = subprocess.run(
                ["fuser", f"{port}/tcp"], capture_output=True, text=True, timeout=5
            )
            if result.stdout.strip():
                for pid in result.stdout.split():
                    pid = pid.strip().rstrip(",")
                    if pid.isdigit():
                        try:
                            os.kill(int(pid), 9)
                            logging.getLogger("start").info("Killed stale process (PID %s) on port %d", pid, port)
                        except OSError:
                            pass
    except Exception:
        pass


def _vite_available():
    """Check whether the Vite frontend project has been installed."""
    return os.path.isdir(os.path.join(FRONTEND_DIR, "node_modules"))


def _start_vite():
    """Launch the Vite dev server as a subprocess and return the Popen object."""
    cmd = _which_any(["pnpm", "pnpm.cmd", "npm", "npm.cmd"])
    if not cmd:
        raise RuntimeError("No package manager found to start Vite")
    is_pnpm = "pnpm" in os.path.basename(cmd).lower()
    args = [cmd, "run", "dev"]
    if not is_pnpm:
        # npm run dev may prompt if no package-lock.json; use --silent to keep output clean
        args = [cmd, "run", "--silent", "dev"]
    proc = subprocess.Popen(
        args,
        cwd=FRONTEND_DIR,
        stdout=sys.stdout,
        stderr=sys.stderr,
    )
    return proc


def _run_orval():
    """Run orval to generate TypeScript types + React Query hooks."""
    cmd = _which_any(["pnpm", "pnpm.cmd", "npm", "npm.cmd"])
    if not cmd:
        logging.getLogger("start").warning("No package manager found, skipping orval generation")
        return False
    is_pnpm = "pnpm" in os.path.basename(cmd).lower()
    args = [cmd, "run", "orval"]
    if not is_pnpm:
        args = [cmd, "run", "--silent", "orval"]
    try:
        subprocess.run(args, cwd=FRONTEND_DIR, check=True, capture_output=True)
        return True
    except subprocess.CalledProcessError as e:
        logging.getLogger("start").warning(
            "orval generation failed (exit %d): %s",
            e.returncode,
            e.stderr.decode("utf-8", errors="ignore")[:500] if e.stderr else "",
        )
        return False
    except FileNotFoundError:
        logging.getLogger("start").warning("Package manager not found, skipping orval generation")
        return False


# ---------------------------------------------------------------------------
# Production static build check
# ---------------------------------------------------------------------------


def _check_prod_static():
    """Warn if production static React build is missing."""
    index = os.path.join(BACKEND_DIR, "presentation", "static", "react", "index.html")
    if not os.path.isfile(index):
        print("[warn] Production mode: static React build not found.", flush=True)
        print("[warn]   Expected: backend/presentation/static/react/index.html", flush=True)
        print("[warn]   Run `cd frontend && pnpm run build` to generate it.", flush=True)
        return False
    return True


# ---------------------------------------------------------------------------
# Analytics toolchain initialization
# ---------------------------------------------------------------------------


def _init_analytics_toolchain():
    """Initialize DuckDB analytics engine and vectorbt screener (optional)."""
    try:
        from shared.infrastructure.database import get_analytics_db
        adb = get_analytics_db()
        health = adb.health_check()
        if health.get("available"):
            rows = health.get("tables_accessible", 0)
            logging.getLogger("start").info(
                "DuckDB analytics: ready (v%s, %s rows accessible)",
                health.get("version", "?"), rows,
            )
            print(f"  [OK] DuckDB analytics engine v{health.get('version', '?')} ({rows} rows)")
        else:
            logging.getLogger("start").warning("DuckDB analytics: unavailable (%s)", health.get("error", "unknown"))
            print("  [SKIP] DuckDB analytics: unavailable, using SQLite fallback")
    except Exception as e:
        logging.getLogger("start").warning("DuckDB analytics init failed: %s", e)
        print(f"  [SKIP] DuckDB analytics: {e}")

    try:
        from domains.backtest.research import _check_vectorbt
        if not _check_vectorbt():
            logging.getLogger("start").info("vectorbt screener: dependency not installed (optional)")
            print("  [SKIP] vectorbt screener: not installed (optional)")
        else:
            logging.getLogger("start").info("vectorbt screener: dependency present, v2 VectorBTScreener not implemented yet")
            print("  [SKIP] vectorbt screener: v2 not implemented yet")
    except Exception as e:
        logging.getLogger("start").warning("vectorbt screener probe failed: %s", e)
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
    parser.add_argument(
        "--reload",
        action="store_true",
        help="v3.4 启用 uvicorn 文件变更热重载（仅 --dev 时生效）。"
             "改后端代码无需 Ctrl+C 重启，文件保存即自动生效。"
             "注意：reload 时正在跑的后台任务（factor calc / prefetch）会被 kill。",
    )
    args = parser.parse_args()

    dev_mode = args.dev
    force_setup = args.setup

    # Auto-setup before anything else
    _auto_setup(dev_mode=dev_mode, force_setup=force_setup)

    # backend/ 加入 sys.path，使得 config / core / strategies 等包可以被直接 import
    sys.path.insert(0, BACKEND_DIR)

    # Logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    )
    logging.getLogger("futu").setLevel(logging.CRITICAL)
    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    logger = logging.getLogger("start")

    # Phase 1: Load config
    print(f"[{datetime.now().strftime('%H:%M:%S')}] Phase 1/4: Loading config...")
    from config import WEB_HOST, WEB_PORT

    port = args.port if args.port is not None else WEB_PORT

    # Phase 1.5: Export OpenAPI spec + orval (dev mode)
    if dev_mode and not args.no_vite and _vite_available():
        print(f"[{datetime.now().strftime('%H:%M:%S')}] Phase 1.5/4: Exporting OpenAPI spec & running orval...")
        try:
            from scripts.export_openapi import export as export_openapi
            export_openapi()
        except Exception as e:
            logger.warning("OpenAPI export failed: %s (frontend types may be stale)", e)

        if _run_orval():
            logger.info("orval: TypeScript types + React Query hooks generated")
    else:
        try:
            from scripts.export_openapi import export as export_openapi
            export_openapi()
        except Exception as e:
            logger.debug("OpenAPI export skipped: %s", e)

    # Phase 2: Prepare backend
    print(f"[{datetime.now().strftime('%H:%M:%S')}] Phase 2/4: Preparing FastAPI backend (may take 1-2s)...")
    _kill_port(port)

    # Phase 2.5: Initialize analytics toolchain
    print(f"[{datetime.now().strftime('%H:%M:%S')}] Phase 2.5/4: Initializing analytics toolchain...")
    _init_analytics_toolchain()

    # Phase 3: Load strategy registry
    print(f"[{datetime.now().strftime('%H:%M:%S')}] Phase 3/4: Loading strategy registry...")
    from domains.strategy.registry import registry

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

    # Phase 4: Start Vite if needed
    print(f"[{datetime.now().strftime('%H:%M:%S')}] Phase 4/4: Starting Vite (if needed)...")

    start_vite = False
    if dev_mode and not args.no_vite:
        if _vite_available():
            start_vite = True
            logger.info("Vite frontend detected at %s", FRONTEND_DIR)
        else:
            logger.warning(
                "--dev requested but %s/node_modules not found. "
                "Run 'pnpm install' in frontend/ first, or use --no-vite.",
                FRONTEND_DIR,
            )

    if not dev_mode:
        _check_prod_static()

    vite_proc = None
    if start_vite:
        _kill_port(VITE_PORT)
        logger.info("Starting Vite dev server on port %d ...", VITE_PORT)
        # 让 Vite 代理到实际后端端口（默认 5023，可通过 --port 覆盖）
        os.environ["VITE_BACKEND_PORT"] = str(port)
        try:
            vite_proc = _start_vite()
        except Exception as e:
            logger.warning("Failed to start Vite: %s", e)
            start_vite = False

    # Graceful shutdown
    def _shutdown(signum, frame):
        print()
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
    try:
        signal.signal(signal.SIGTERM, _shutdown)
    except (ValueError, AttributeError):
        pass

    # Print service URLs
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
    print(f"  [READY] FastAPI is bound to http://{WEB_HOST}:{port}, press Ctrl+C to stop")
    print(f"  [HINT]  Health check: curl http://{WEB_HOST}:{port}/api/v1/meta/health")
    print(f"  [HINT]  Swagger UI: http://{WEB_HOST}:{port}/docs")
    print(f"  [HINT]  OpenAPI spec: http://{WEB_HOST}:{port}/openapi.json")
    print()

    # Run uvicorn
    try:
        import uvicorn
        # v3.4: --dev --reload 启用 uvicorn 文件变更热重载
        # 不引入 watchdog：uvicorn 内置 stat 轮询 watcher（3-5s 延迟，0 依赖）
        use_reload = dev_mode and getattr(args, "reload", False)
        uvicorn.run(
            "backend.presentation.main:app",
            host=WEB_HOST,
            port=port,
            log_level="info",
            access_log=False,
            reload=use_reload,
            reload_dirs=["backend"] if use_reload else None,
        )
    finally:
        if vite_proc and vite_proc.poll() is None:
            vite_proc.terminate()
            vite_proc.wait(timeout=5)


if __name__ == "__main__":
    main()
