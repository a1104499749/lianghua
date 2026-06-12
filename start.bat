@echo off
REM Use conda environment python
set CONDA_ENV=lianghua
set PYTHON_EXE=%USERPROFILE%\.workbuddy\binaries\python\envs\%CONDA_ENV%\Scripts\python.exe

if not exist "%PYTHON_EXE%" (
    echo [ERROR] Conda environment '%CONDA_ENV%' not found at:
    echo   %PYTHON_EXE%
    echo Please create the environment first or update CONDA_ENV in this script.
    pause
    exit /b 1
)

"%PYTHON_EXE%" "%~dp0start.py" %*
