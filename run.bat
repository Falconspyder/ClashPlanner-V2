@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>&1
if errorlevel 1 goto :python_command
py -3.12 -c "import sys; print(sys.version)" >nul 2>&1
if errorlevel 1 goto :py_default
py -3.12 app.py
if errorlevel 1 pause
exit /b
:py_default
py -3 -c "import sys; assert sys.version_info >= (3,11)" >nul 2>&1
if errorlevel 1 goto :python_command
py -3 app.py
if errorlevel 1 pause
exit /b
:python_command
where python >nul 2>&1
if errorlevel 1 goto :missing
python -c "import sys; assert sys.version_info >= (3,11)" >nul 2>&1
if errorlevel 1 goto :missing
python app.py
if errorlevel 1 pause
exit /b
:missing
echo Python 3.11 or newer is required. Install it from python.org and try again.
pause
exit /b 1
