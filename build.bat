@echo off
::  Build Super Fusion into a single-file Windows .exe (dist\SuperFusion.exe).
::  Uses the project's .venv if there is one, otherwise system Python.

echo.
echo  Super Fusion - build
echo  ====================

if exist ".venv\Scripts\python.exe" (
    set PYTHON=.venv\Scripts\python.exe
    set PIP=.venv\Scripts\pip.exe
) else (
    set PYTHON=python
    set PIP=pip
)

echo.
echo  Installing / checking dependencies...
%PIP% install --quiet --upgrade pyinstaller
%PIP% install --quiet -r requirements.txt
if errorlevel 1 (
    echo  ERROR: dependency install failed. Is Python on PATH?
    pause
    exit /b 1
)

echo.
echo  Building SuperFusion.exe ...
%PYTHON% -m PyInstaller ^
    --noconfirm ^
    --onefile ^
    --windowed ^
    --name "SuperFusion" ^
    --icon assets\favicon.ico ^
    --add-data "assets\favicon.ico;assets" ^
    --add-data "assets\favicon.png;assets" ^
    --collect-data customtkinter ^
    --collect-data tkinterdnd2 ^
    --hidden-import tkinterdnd2 ^
    main.py

if errorlevel 1 (
    echo.
    echo  BUILD FAILED - see the output above.
    pause
    exit /b 1
)

echo.
echo  Done.  dist\SuperFusion.exe
echo.
pause
