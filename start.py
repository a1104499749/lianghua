#!/usr/bin/env python3
"""
Unified startup script for lianghua quant system.

Usage:
    python start.py                # Production mode: Flask only (serves static files)
    python start.py --dev          # Dev mode: Flask + Vite dev server (if node_modules exists)
    python start.py --dev --no-vite  # Dev mode but skip Vite
    python start.py --port 8080    # Custom Flask port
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
FRONTEND_DIR = os.path.join(BACKEND_DIR, "web", "frontend")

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
    npm_cmd = "npm.cmd" if sys.platform == "win32" else "npm"
    proc = subprocess.Popen(
        [npm_cmd, "run", "dev"],
        cwd=FRONTEND_DIR,
        # Let Vite inherit our stdout so its URL banner is visible.
        stdout=sys.stdout,
        stderr=sys.stderr,
    )
    return proc


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Start the lianghua Flask backend (and optionally the Vite dev server)."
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
        help="Flask listen port (default: from config.py, usually 5023).",
    )
    parser.add_argument(
        "--no-vite",
        action="store_true",
        help="Skip the Vite dev server even in --dev mode.",
    )
    args = parser.parse_args()

    # ---- Logging ---------------------------------------------------------
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    )

    # ---- Phase 1: Load config (fast) ------------------------------------
    print(f"[{__import__('datetime').datetime.now().strftime('%H:%M:%S')}] Phase 1/4: Loading config...")
    from config import WEB_HOST, WEB_PORT

    port = args.port if args.port is not None else WEB_PORT

    # ---- Phase 2: Create Flask app (slow ~1.5s) ------------------------
    print(f"[{__import__('datetime').datetime.now().strftime('%H:%M:%S')}] Phase 2/4: Creating Flask app (may take 1-2s)...")
    from web.app import app, create_app
    create_app()
    _kill_port(port)  # Kill any process using the target port

    # ---- Phase 3: Load strategy registry (fast if lazy-loaded) ------------
    print(f"[{__import__('datetime').datetime.now().strftime('%H:%M:%S')}] Phase 3/4: Loading strategy registry...")
    from strategies.registry import registry
    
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
                "Run 'npm install' in web/frontend/ first, or use --no-vite.",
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
    print(f"  Flask backend : http://{WEB_HOST}:{port}")
    if vite_proc:
        print(f"  Vite dev      : http://localhost:{VITE_PORT}")
        print(f"  (Vite proxies /api and /ws to Flask on port {port})")
    else:
        print(f"  Static React  : http://{WEB_HOST}:{port}/react/")
    print("=" * 60)
    print()

    # ---- Run Flask in the main thread ------------------------------------
    # debug=False avoids the reloader spawning a second process that would
    # bypass our signal handlers.  If you need auto-reload during development
    # use Vite's HMR for the frontend and restart Flask manually.
    try:
        app.run(host=WEB_HOST, port=port, debug=False, use_reloader=False)
    finally:
        # If Flask exits normally (unlikely) make sure Vite is cleaned up too.
        if vite_proc and vite_proc.poll() is None:
            vite_proc.terminate()
            vite_proc.wait(timeout=5)


if __name__ == "__main__":
    main()
