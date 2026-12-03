@echo off
if exist ".venv\ready" exit /b 0
set "PY=py -3"
%PY% --version >nul 2>nul || set "PY=python"
%PY% -c "import sys; sys.exit(sys.version_info < (3, 12))" >nul 2>nul || goto nopython
echo First run: installing Python libraries (internet needed)...
%PY% -m venv .venv || goto failed
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto failed
echo ok> ".venv\ready"
exit /b 0
:nopython
echo Python 3.12 or newer is required: https://www.python.org/downloads/
exit /b 1
:failed
echo Installation of libraries failed.
exit /b 1
