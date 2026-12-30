@echo off
REM One-time setup for mobile automation: Node.js, adb, Appium, UiAutomator2 driver.
REM Double-click to run. Windows may ask for permission while installing Node.js.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup_mobile.ps1"
pause
