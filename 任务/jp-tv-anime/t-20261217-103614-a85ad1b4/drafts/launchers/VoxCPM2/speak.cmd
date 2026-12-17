@echo off
setlocal DisableDelayedExpansion
"%~dp0.venv\Scripts\python.exe" -X utf8 "%~dp0speak.py" %*
exit /b %ERRORLEVEL%
