@echo off
cd /d "%LOCALAPPDATA%\Programs\vbqu\AiFTP" || exit /b 1
".venv\Scripts\python.exe" app.py
if errorlevel 1 pause
