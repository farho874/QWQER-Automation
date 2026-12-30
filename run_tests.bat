@echo off
REM ============================================================
REM  QWQER Automation - double-click this file to run the tests
REM  Extra pytest options can be passed too, e.g.:
REM     run_tests.bat --slowmo 3000
REM ============================================================

REM Always run from the folder this file lives in
cd /d "%~dp0"

echo.
echo ===== Running QWQER automation tests =====
echo.

python -m pytest %*
set RESULT=%ERRORLEVEL%

REM Find the newest PDF report
set "LATEST="
for /f "delims=" %%F in ('dir /b /o-d "reports\QWQER_Test_Report_*.pdf" 2^>nul') do (
    set "LATEST=%%F"
    goto :found
)
:found

echo.
if %RESULT%==0 (
    echo ===== ALL TESTS PASSED =====
) else (
    echo ===== SOME TESTS FAILED - details and screenshots are in the PDF report =====
)
if defined LATEST echo PDF report: %~dp0reports\%LATEST%
echo.

REM Open the PDF report
if defined LATEST if not "%NO_REPORT%"=="1" start "" "reports\%LATEST%"

pause
exit /b %RESULT%
