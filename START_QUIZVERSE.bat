@echo off
title QUIZVERSE - One-Click Launcher
echo Launching QUIZVERSE Assessment Platform...
C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start_local.ps1"
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo Startup encountered an issue. Review the message above.
    exit /b %ERRORLEVEL%
)
