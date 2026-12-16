@echo off
setlocal
cd /d "%~dp0.."
if not exist ".venv\Scripts\pythonw.exe" (
  echo AI-Lab virtual environment not found.
  pause
  exit /b 1
)
start "Ripuli AI Lab" ".venv\Scripts\pythonw.exe" "%~dp0app.py"
