@echo off
rem Start CashPilot by double-clicking this file in File Explorer (Windows).
rem
rem What it does:
rem   1. Goes to the CashPilot folder (the folder this file is in).
rem   2. The first time only: creates the virtual environment (.venv) and installs
rem      pandas and seaborn from requirements.txt. This needs internet once and
rem      takes about a minute.
rem   3. Starts CashPilot's window (python app.py). This black window stays open
rem      behind it while CashPilot runs; close it after CashPilot closes.
rem      (The terminal version is still there: python main.py.)
rem
rem If Windows shows "Windows protected your PC", click More info, then Run anyway.

rem %~dp0 is this file's folder; go there so CashPilot finds its files.
cd /d "%~dp0"

if not exist ".venv\.cashpilot-installed" (
    echo First run: setting up CashPilot. This takes about a minute and needs internet...
    if not exist ".venv\Scripts\python.exe" (
        py -3 -m venv .venv 2>nul || python -m venv .venv
    )
)
if not exist ".venv\Scripts\python.exe" (
    echo Python 3 was not found. Install Python 3.10 or newer from https://www.python.org
    echo and tick "Add python.exe to PATH" during the install. Then double-click this file again.
    pause
    exit /b 1
)
if not exist ".venv\.cashpilot-installed" (
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt && type nul > ".venv\.cashpilot-installed"
)
if not exist ".venv\.cashpilot-installed" (
    echo Could not install pandas and seaborn. Check your internet connection and try again.
    pause
    exit /b 1
)

rem The window needs tkinter, which comes with Python from python.org.
".venv\Scripts\python.exe" -c "import tkinter" >nul 2>&1
if errorlevel 1 (
    echo This Python can't open windows: it doesn't include tkinter.
    echo Reinstall Python from https://www.python.org with "tcl/tk and IDLE" ticked,
    echo delete the .venv folder, and double-click this file again.
    pause
    exit /b 1
)

echo Starting CashPilot... (its window may open behind this one)
".venv\Scripts\python.exe" app.py
echo.
echo CashPilot has closed. You can close this window.
pause
