@echo off
setlocal enabledelayedexpansion
set ERR=0

:: ==========================================
:: Find Python
:: ==========================================
set PY_CMD=

where python3 >nul 2>nul
if %errorlevel%==0 (
    set PY_CMD=python3
) else (
    where python >nul 2>nul
    if !errorlevel!==0 (
        python --version 2>nul | find "Python 3" >nul
        if !errorlevel!==0 set PY_CMD=python
    )
)

if "%PY_CMD%"=="" (
    echo Python 3 is required. Install from https://python.org
    pause
    exit /b 1
)

echo System: %PY_CMD%
%PY_CMD% --version || set ERR=1

:: ==========================================
:: Create virtual environment
:: ==========================================
if not exist ".venv\Scripts\python.exe" (
    if exist ".venv" (
        echo Removing incompatible venv ^(created by WSL^)...
        rmdir /s /q .venv || set ERR=1
    )
    echo Creating virtual environment...
    %PY_CMD% -m venv .venv || set ERR=1
)

set PYTHON_CMD=.venv\Scripts\python.exe
set PIP_CMD=.venv\Scripts\pip.exe

echo Using: !PYTHON_CMD!
!PYTHON_CMD! --version || set ERR=1

:: ==========================================
:: Install Python packages (skip if present)
:: ==========================================
!PYTHON_CMD! -c "import jinja2" 2>nul
if errorlevel 1 (
    echo Installing jinja2...
    !PIP_CMD! install -q jinja2 || set ERR=1
)

!PYTHON_CMD! -c "import playwright" 2>nul
if errorlevel 1 (
    echo Installing playwright...
    !PIP_CMD! install -q playwright || set ERR=1
    echo Downloading Chromium...
    !PYTHON_CMD! -m playwright install chromium || set ERR=1
)

:: ==========================================
:: Build
:: ==========================================
if "%1"=="" (
    echo No parameters. Building all profiles + visibility levels...
    for /d %%p in (roles\*) do (
        for %%v in (private public) do (
            echo --------------------------------------------
            echo Profile: %%~nxp ^| Lang: en ^| Theme: 2026 ^| Visibility: %%v
            echo --------------------------------------------
            !PYTHON_CMD! scripts\build.py -p "%%~nxp" -l en -t 2026 -v %%v || set ERR=1
        )
    )
) else if "%2"=="" (
    echo Usage:
    echo   bootstrap.bat                                           -- Build ALL profiles + visibility levels
    echo   bootstrap.bat ^<profile^> ^<lang^> [theme] [visibility] -- Build specific
    echo.
    echo Examples:
    echo   bootstrap.bat lead-engineer en
    echo   bootstrap.bat lead-engineer en 2026 private
    echo   bootstrap.bat senior-engineer en 2026 public
    goto :eof
) else (
    set THEME=2026
    set VIS=private
    if not "%3"=="" set THEME=%3
    if not "%4"=="" set VIS=%4
    !PYTHON_CMD! scripts\build.py -p %1 -l %2 -t !THEME! -v !VIS! || set ERR=1
)

echo Done.
if %ERR%==1 (
    echo One or more steps failed. Check output above.
    pause
) else (
    timeout /t 3 >nul
)
