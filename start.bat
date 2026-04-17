@echo off
chcp 65001 >nul

:: Kill any existing process on port 8765
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8765 " ^| findstr "LISTENING"') do (
    echo Killing existing process %%a on port 8765...
    taskkill /PID %%a /F >nul 2>&1
)

echo ========================================
echo   IngestSync  http://localhost:8765
echo ========================================
echo.

start http://localhost:8765
python -m uvicorn main:app --reload --port 8765

pause
