@echo off
REM ============================================================
REM  QWQER Automation - NEGATIVE tests only (invalid input must be refused)
REM  Merchant login / Place Order / Pickup Request, Admin login / Scans, App login.
REM  Without the cases that create junk data when the app has a bug:
REM     run_negative.bat -m "negative and not creates_data"
REM ============================================================
if "%~1"=="" (
    call "%~dp0run_tests.bat" -m negative
) else (
    call "%~dp0run_tests.bat" %*
)
