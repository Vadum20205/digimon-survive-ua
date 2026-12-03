@echo off
cd /d "%~dp0"
call "%~dp0setup.bat"
if errorlevel 1 goto end
".venv\Scripts\python.exe" -X utf8 "patcher\patcher.py" --restore %*
:end
pause
