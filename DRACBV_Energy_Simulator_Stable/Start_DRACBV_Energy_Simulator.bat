@echo off
setlocal
chcp 65001 >nul
title DRACBV Energy Simulator (Stable - Port 8501)
cd /d "%~dp0"

set "PY_EXE="
set "PY_ARGS="

if exist "%~dp0.venv\Scripts\python.exe" (
    "%~dp0.venv\Scripts\python.exe" -m streamlit --version >nul 2>&1
    if not errorlevel 1 (
        set "PY_EXE=%~dp0.venv\Scripts\python.exe"
    )
)

if not defined PY_EXE if exist "%~dp0..\.venv\Scripts\python.exe" (
    "%~dp0..\.venv\Scripts\python.exe" -m streamlit --version >nul 2>&1
    if not errorlevel 1 (
        set "PY_EXE=%~dp0..\.venv\Scripts\python.exe"
    )
)

if not defined PY_EXE if exist "%~dp0..\current_model\.venv\Scripts\python.exe" (
    "%~dp0..\current_model\.venv\Scripts\python.exe" -m streamlit --version >nul 2>&1
    if not errorlevel 1 (
        set "PY_EXE=%~dp0..\current_model\.venv\Scripts\python.exe"
    )
)

if not defined PY_EXE (
    python -m streamlit --version >nul 2>&1
    if not errorlevel 1 (
        set "PY_EXE=python"
    )
)

if not defined PY_EXE (
    py -3 -m streamlit --version >nul 2>&1
    if not errorlevel 1 (
        set "PY_EXE=py"
        set "PY_ARGS=-3"
    )
)

if not defined PY_EXE (
    echo [ERROR] Python 3.10+ with Streamlit was not found on this machine.
    echo Please create a virtual environment and install dependencies:
    echo     python -m venv .venv
    echo     .venv\Scripts\pip install -r requirements.txt
    pause
    exit /b 1
)

echo ====================================================================
echo   DRACBV Energy Simulator - Stable Work Edition (Port 8501)
echo ====================================================================
echo.
echo Launching with: %PY_EXE% %PY_ARGS%
echo The browser will open automatically. Close this window to stop the server.
"%PY_EXE%" %PY_ARGS% -m streamlit run app.py --server.port 8501 --server.headless false

if errorlevel 1 (
    echo.
    echo [ERROR] Streamlit exited with an error.
    pause
)
endlocal
