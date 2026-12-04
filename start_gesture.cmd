@echo off
setlocal
cd /d "%~dp0"
set "GESTURE_PYTHON=%CARDDEPTHS_GESTURE_PYTHON%"
if not defined GESTURE_PYTHON set "GESTURE_PYTHON=python"
"%GESTURE_PYTHON%" --version >nul 2>&1
if errorlevel 1 (
  echo Set CARDDEPTHS_GESTURE_PYTHON to a Python environment with PySide6 and MediaPipe.
  pause
  exit /b 1
)
set "GESTURE_PUBLISH=%~1"
if not defined GESTURE_PUBLISH set "GESTURE_PUBLISH=http://127.0.0.1:8097/pointer"
"%GESTURE_PYTHON%" "%~dp0tools\gesture_control.py" --publish "%GESTURE_PUBLISH%"
if errorlevel 1 pause
