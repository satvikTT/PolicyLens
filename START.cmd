@echo off
setlocal
cd /d "%~dp0"
title PolicyLens
echo.
echo  PolicyLens   /   Local evidence search
echo.
if exist ".venv\Scripts\python.exe" goto deps
echo Creating an isolated Python environment...
py -3.12 -m venv .venv 2>nul
if exist ".venv\Scripts\python.exe" goto deps
python -m venv .venv
if errorlevel 1 goto python_error
:deps
if not exist ".venv\policylens.lock" goto install
fc /b "requirements.lock" ".venv\policylens.lock" >nul 2>&1
if not errorlevel 1 goto launch
:install
echo Installing packages for this project. Internet is required on first use.
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check --only-binary=:all: -r requirements.lock
if errorlevel 1 goto failed
copy /y "requirements.lock" ".venv\policylens.lock" >nul
:launch
".venv\Scripts\python.exe" run.py %*
if errorlevel 1 goto failed
exit /b 0
:python_error
echo Python could not start. Install 64-bit Python 3.12 and enable the Python launcher.
:failed
echo.
echo Startup stopped. See the message above or the troubleshooting section of README.md.
pause
exit /b 1
