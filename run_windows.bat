@echo off
REM VANET Traffic Monitoring System - Windows Runner
REM Run this from Command Prompt or PowerShell

echo ========================================
echo  VANET Traffic Monitoring System
echo ========================================
echo.

cd /d "%~dp0"

REM Check if Python is available
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python not found. Please install Python 3.8+
    echo Download: https://www.python.org/downloads/
    pause
    exit /b 1
)

REM Check if required files exist
if not exist "central_control_udp.py" (
    echo ERROR: Required Python files not found.
    echo Make sure you're in the CN project directory.
    pause
    exit /b 1
)

echo Starting Central Control Unit (UDP)...
start "Central Server" python central_control_udp.py

timeout /t 2 >nul

echo Starting 3 Traffic Controllers...
start "Controller 1" python traffic_controller_udp.py TSC-001 localhost 8765
start "Controller 2" python traffic_controller_udp.py TSC-002 localhost 8765
start "Controller 3" python traffic_controller_udp.py TSC-003 localhost 8765

echo.
echo ========================================
echo  System Started!
echo ========================================
echo.
echo Open each window to see:
echo   - Central Server: Dashboard with all controllers
echo   - Controllers: Traffic data being sent
echo.
echo Press Ctrl+C in each window to stop.
echo.
pause
