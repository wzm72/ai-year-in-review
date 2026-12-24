@echo off
setlocal
chcp 65001 >nul
set "PYTHONUTF8=1"
cd /d "%~dp0"

set "VENV_PY=%~dp0.venv\Scripts\python.exe"

if not exist "%VENV_PY%" (
    echo [INFO] .venv not found, creating virtual environment...
    python -m venv "%~dp0.venv"
    if errorlevel 1 (
        echo [ERROR] Failed to create .venv. Please ensure Python 3.11+ is installed.
        pause
        exit /b 1
    )
    "%VENV_PY%" -m pip install -q zstandard
    if errorlevel 1 (
        echo [ERROR] Failed to install dependency: zstandard.
        pause
        exit /b 1
    )
)

echo [INFO] Running AI-Year-In-Review...
"%VENV_PY%" "%~dp0run.py" %*
set "EXIT_CODE=%errorlevel%"

if not "%EXIT_CODE%"=="0" (
    echo.
    echo [ERROR] Execution failed ^(exit code: %EXIT_CODE%^).
    pause
    exit /b %EXIT_CODE%
)

endlocal
exit /b 0
