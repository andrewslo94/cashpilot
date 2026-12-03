#!/bin/bash
# Start CashPilot by double-clicking this file in Finder (Mac).
#
# What it does:
#   1. Goes to the CashPilot folder (the folder this file is in).
#   2. The first time only: creates the virtual environment (.venv) and installs
#      pandas and seaborn from requirements.txt. This needs internet once and
#      takes about a minute.
#   3. Starts CashPilot (python main.py) in this Terminal window.
#
# If macOS won't open it: right-click the file, choose Open, then Open again
# (or allow it in System Settings > Privacy & Security > Open Anyway).
# If it opens in a text editor instead of Terminal, run this once in Terminal
# from the CashPilot folder:   chmod +x "Start CashPilot.command"

# "$0" is this file's location; go to its folder so CashPilot finds its files.
cd "$(dirname "$0")" || exit 1

# The marker file is written only after a complete install, so an install
# that was interrupted is simply tried again next time.
if [ ! -f ".venv/.cashpilot-installed" ]; then
    echo "First run: setting up CashPilot. This takes about a minute and needs internet..."
    if ! command -v python3 > /dev/null 2>&1; then
        echo "Python 3 isn't installed. Install Python 3.10 or newer from https://www.python.org,"
        echo "then double-click this file again."
        exit 1
    fi
    if [ ! -x ".venv/bin/python" ]; then
        python3 -m venv .venv || { echo "Couldn't create the virtual environment."; exit 1; }
    fi
    if ! .venv/bin/python -m pip install -r requirements.txt; then
        echo "Couldn't install pandas and seaborn. Check your internet connection and try again."
        exit 1
    fi
    touch ".venv/.cashpilot-installed"
    echo "Setup finished."
fi

.venv/bin/python main.py
echo
echo "CashPilot has closed. You can close this window."
