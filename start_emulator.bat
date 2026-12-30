@echo off
REM Opens the 'qwqer_test' Android emulator (tests also start it automatically if it isn't running).
REM Run from File Explorer (double-click) or a terminal:  start_emulator.bat
cd /d "%~dp0"
python -m utils.emulator
pause
