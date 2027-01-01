@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 goto missing
py -3 -c "import sys; sys.exit(sys.version_info < (3,11))" || goto missing
set "dest=%LOCALAPPDATA%\Programs\vbqu\AiFTP"
if not exist "%dest%" mkdir "%dest%" || goto failed
for %%F in (app.py aiftp_mcp.py agent.py files.py index.html requirements.txt LICENSE README.md) do copy /Y "%%F" "%dest%\" >nul || goto failed
py -3 -m venv "%dest%\.venv" || goto failed
"%dest%\.venv\Scripts\python.exe" -m pip install -r "%dest%\requirements.txt" || goto failed
copy /Y "AiFTP.cmd" "%APPDATA%\Microsoft\Windows\Start Menu\Programs\AiFTP.cmd" >nul || goto failed
"%dest%\.venv\Scripts\python.exe" "%dest%\aiftp_mcp.py" --config > "%dest%\aiftp-mcp.json" || goto failed
call AiFTP.cmd
exit /b
:missing
echo Install Python 3.11 or later with the Windows Python launcher from python.org first.
pause
exit /b 1
:failed
echo Setup failed. Extract the entire ZIP and check your connection.
pause
exit /b 1
