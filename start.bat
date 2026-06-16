@echo off
REM One-click startup for lianghua quant system
REM Prefers .venv Python if available (avoids Python 3.11 path issues)

setlocal

set "VENV_PY=%~dp0.venv\Scripts\python.exe"

if exist "%VENV_PY%" (
    "%VENV_PY%" "%~dp0start.py" %*
) else (
    python "%~dp0start.py" %*
)

endlocal
