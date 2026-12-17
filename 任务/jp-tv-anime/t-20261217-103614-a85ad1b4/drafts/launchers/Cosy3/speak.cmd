@echo off
setlocal
set "COSY3_HOME=%~dp0."
"%~dp0.venv\Scripts\python.exe" -B -X utf8 "%~dp0run_voice.py" %*
exit /b %errorlevel%
