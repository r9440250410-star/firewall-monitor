@echo off
setlocal enabledelayedexpansion
title Firewall Monitor
cd /d "%~dp0"

:: Locate Python 3.12+
set "PYTHON_EXE="
if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
    set "PYTHON_EXE=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
) else if exist "%ProgramFiles%\Python312\python.exe" (
    set "PYTHON_EXE=%ProgramFiles%\Python312\python.exe"
) else (
    for /f "delims=" %%I in ('where python 2^>nul') do (
        if not defined PYTHON_EXE (
            set "PYTHON_EXE=%%I"
        )
    )
)

if not defined PYTHON_EXE (
    echo ===========================================================
    echo [ERROR] Python 3.12+ was not found on your system.
    echo Please install Python and ensure it is added to PATH.
    echo ===========================================================
    pause
    exit /b 1
)

:: Run unified single-window launcher
"!PYTHON_EXE!" "%~dp0launcher.py"

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo Launcher exited with code %ERRORLEVEL%.
    pause
)
