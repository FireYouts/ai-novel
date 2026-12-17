@echo off
"%~dp0.venv\Scripts\python.exe" -B -I -S -u -X utf8 "%~dp0speak.py" --device cuda:0 %*
exit /b %errorlevel%
