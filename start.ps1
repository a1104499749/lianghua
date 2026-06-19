# lianghua Quant System - Windows PowerShell startup script
# One command for dev / production; auto-handles venv, deps and front/back ends.
#
# Usage:
#   .\start.ps1              # Production: FastAPI + static React build
#   .\start.ps1 -dev         # Development: FastAPI + Vite HMR
#   .\start.ps1 -port 8080   # Custom backend port
#   .\start.ps1 -setup       # Force reinstall dependencies
#   .\start.ps1 -reset       # Delete .venv and rebuild
#   .\start.ps1 -dev -noVite  # Dev mode without Vite

param(
    [switch]$dev,
    [switch]$setup,
    [switch]$reset,
    [switch]$noVite,
    [int]$port = 0
)

$ErrorActionPreference = "Stop"

# Project root
$ROOT_DIR = $PSScriptRoot

# Prevent writing __pycache__ into system Python directories (sandbox compatibility)
$env:PYTHONDONTWRITEBYTECODE = "1"

function Write-Log {
    param([string]$Message, [string]$Level = "INFO")
    $timestamp = Get-Date -Format "HH:mm:ss"
    switch ($Level) {
        "INFO"  { Write-Host "[$timestamp] [INFO] $Message" }
        "WARN"  { Write-Host "[$timestamp] [WARN] $Message" -ForegroundColor Yellow }
        "ERROR" { Write-Host "[$timestamp] [ERROR] $Message" -ForegroundColor Red }
        "OK"    { Write-Host "[$timestamp] [OK] $Message" -ForegroundColor Green }
    }
}

# Pick Python interpreter:
# 1) existing project .venv (preferred, matches industry practice)
# 2) Windows py launcher for 3.13
# 3) system python (start.py will check version and create .venv if needed)
function Get-PythonCommand {
    $venvPy = Join-Path $ROOT_DIR ".venv\Scripts\python.exe"
    if (Test-Path $venvPy) {
        try {
            $ver = & $venvPy --version 2>$null
            if ($ver -match "3\.(1[3-9]|[2-9][0-9])") {
                return @($venvPy)
            }
            Write-Log ".venv Python version is too old; will rebuild" "WARN"
        } catch {}
    }

    if (Get-Command py -ErrorAction SilentlyContinue) {
        try {
            $ver = & py -3.13 --version 2>$null
            if ($ver -match "3\.13") {
                return @("py", "-3.13")
            }
        } catch {}
    }

    if (Get-Command python -ErrorAction SilentlyContinue) {
        return @("python")
    }

    Write-Log "Python not found. Please install Python >= 3.13 and add it to PATH." "ERROR"
    exit 1
}

# Build arguments passed through to start.py
$startArgs = @((Join-Path $ROOT_DIR "start.py"))
if ($dev) { $startArgs += "--dev" }
if ($setup) { $startArgs += "--setup" }
if ($noVite) { $startArgs += "--no-vite" }
if ($port -ne 0) { $startArgs += @("--port", $port) }

Write-Host ("=" * 60)
Write-Host "  lianghua Quant System - Startup Script"
Write-Host ("=" * 60)
Write-Host ""

# Reset mode: remove .venv then continue; start.py will recreate it
if ($reset) {
    $venvDir = Join-Path $ROOT_DIR ".venv"
    if (Test-Path $venvDir) {
        Write-Log "Reset mode: deleting .venv ..." "WARN"
        Remove-Item $venvDir -Recurse -Force
        Write-Log ".venv deleted" "OK"
    } else {
        Write-Log ".venv not found, nothing to reset" "INFO"
    }
}

$pyCmd = @(Get-PythonCommand)
$pyLabel = $pyCmd -join ' '
Write-Log "Using Python: $pyLabel" "OK"
$argString = ($startArgs | Select-Object -Skip 1) -join ' '
Write-Log "Launching: start.py $argString" "INFO"

# Delegate everything to start.py (env creation, deps, startup).
# pyCmd may be a single-element array (.venv path), so splat safely.
if ($pyCmd.Count -eq 1) {
    & $pyCmd[0] $startArgs
} else {
    & $pyCmd[0] $pyCmd[1] $startArgs
}
