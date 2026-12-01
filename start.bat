@echo off
title AI-OS Doctor Web Application
cd /d "%~dp0"
echo ====================================================================
echo   Launching AI-OS Doctor (Web-Based Autonomous Monitoring Engine)
echo ====================================================================

set DISABLE_SQLALCHEMY_CEXT=1

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" run_web.py %*
) else (
    python run_web.py %*
)

pause

