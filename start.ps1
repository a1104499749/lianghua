# lianghua 量化系统 - Windows PowerShell 启动脚本
# 快速启动项目（如果.venv存在），否则自动搭建环境
# 使用方法: .\start.ps1 [--dev] [--quick] [--check] [--reset]

param(
    [switch]$dev,
    [switch]$check,
    [switch]$reset,
    [switch]$quick,
    [int]$port = 5023
)

$ErrorActionPreference = "Stop"

# 项目根目录
$ROOT_DIR = $PSScriptRoot
$VENV_DIR = Join-Path $ROOT_DIR ".venv"
$VENV_PYTHON = Join-Path $VENV_DIR "Scripts\python.exe"

# 日志函数（带时间戳）
function Write-Log {
    param([string]$Message, [string]$Level = "INFO")
    $timestamp = Get-Date -Format "HH:mm:ss"
    switch ($Level) {
        "INFO" { Write-Host "[$timestamp] [INFO] $Message" }
        "WARN" { Write-Host "[$timestamp] [WARN] $Message" -ForegroundColor Yellow }
        "ERROR" { Write-Host "[$timestamp] [ERROR] $Message" -ForegroundColor Red }
        "OK" { Write-Host "[$timestamp] [OK] $Message" -ForegroundColor Green }
    }
}

# 主逻辑
function Start-Project {
    $argsList = @()
    if ($dev) { $argsList += "--dev" }
    if ($check) { $argsList += "--check" }
    if ($reset) { $argsList += "--reset" }
    if ($quick) { $argsList += "--quick" }
    if ($port -ne 5023) { $argsList += "--port"; $argsList += $port }
    
    Write-Log "Starting project with arguments: $($argsList -join ' ')" "INFO"
    
    if (-not (Test-Path $VENV_PYTHON)) {
        Write-Log "Python not found in .venv: $VENV_PYTHON" "ERROR"
        Write-Log "Please ensure .venv is created correctly" "ERROR"
        exit 1
    }
    
    & $VENV_PYTHON (Join-Path $ROOT_DIR "start.py") $argsList
}

# ============================================================================
# 主流程
# ============================================================================

Write-Host "=" * 60
Write-Host "  lianghua Quant System - Startup Script"
Write-Host "=" * 60
Write-Host ""

# 处理reset模式
if ($reset) {
    Write-Log "Reset mode: Deleting .venv..." "WARN"
    if (Test-Path $VENV_DIR) {
        Remove-Item $VENV_DIR -Recurse -Force
        Write-Log ".venv deleted" "OK"
    }
    Write-Log "Please re-run the script without --reset to rebuild the environment" "INFO"
    exit 0
}

# 检查.venv是否存在
Write-Log "Checking virtual environment..." "INFO"
if (Test-Path $VENV_PYTHON) {
    Write-Log "Virtual environment found: $VENV_DIR" "OK"
    
    # 快速启动路径
    if ($quick) {
        Write-Log "Quick start mode: Skipping detailed checks..." "INFO"
        Start-Project
        exit 0
    }
    
    # 正常启动（带检查）
    Write-Log "Starting project with environment checks..." "INFO"
    Start-Project
} else {
    Write-Log "Virtual environment not found. Please create .venv first:" "ERROR"
    Write-Log "  Run: python -m venv .venv" "INFO"
    Write-Log "  Then: .venv\Scripts\python.exe start.py --setup" "INFO"
    exit 1
}
