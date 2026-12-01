@echo off
start "Face Attendance Backend" cmd /k "cd /d %~dp0backend && .venv\Scripts\python.exe app.py"
start "Face Attendance Frontend" cmd /k "cd /d %~dp0frontend && npm run dev"
