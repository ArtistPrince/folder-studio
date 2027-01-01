@echo off
setlocal
title Folder Studio
cd /d "%~dp0"
set "PY="
py -3 --version >nul 2>&1
if %errorlevel% equ 0 set "PY=py -3"
if defined PY goto run
python --version >nul 2>&1
if %errorlevel% equ 0 set "PY=python"
if not defined PY goto nopython
:run
%PY% -B "app\main.py" %*
if errorlevel 1 pause
exit /b

:nopython
echo Folder Studio needs Python 3.9 or newer, and it wasn't found on this PC.
echo.
echo Get it from https://www.python.org/downloads/ and tick "Add python.exe to PATH"
echo in the installer. Then start this file again.
echo.
pause
