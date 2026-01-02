@echo off
echo Starting AI Agent Application...
echo.

REM Start the FastAPI backend server in a new window
echo Starting Backend Server...
start "Backend Server" cmd /k "python server.py"

REM Wait a moment for the backend to initialize
timeout /t 3 /nobreak > nul

REM Start the frontend dev server in a new window
echo Starting Frontend Server...
start "Frontend Server" cmd /k "cd ui && npm run dev"

echo.
echo Both servers are starting in separate windows.
echo Backend: http://localhost:8000
echo Frontend: http://localhost:3000
echo.
echo Press any key to close this window (servers will continue running)...
pause > nul
