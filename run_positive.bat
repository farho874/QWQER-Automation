@echo off
REM ============================================================
REM  QWQER Automation - POSITIVE tests only (the full order flow + app check)
REM  Extra pytest options can be added, e.g.:  run_positive.bat --slowmo 3000
REM ============================================================
call "%~dp0run_tests.bat" -m positive %*
