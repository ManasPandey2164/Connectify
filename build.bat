@echo off
setlocal

echo ==============================================
echo Building Connectify (React + FastAPI)
echo ==============================================

echo [1/2] Building frontend...
cd connectify
call npm.cmd run build
if %ERRORLEVEL% neq 0 (
    echo Frontend build failed!
    exit /b %ERRORLEVEL%
)
cd ..

echo [2/2] Verifying backend tests...
cd backend
python -m pytest tests
if %ERRORLEVEL% neq 0 (
    echo Backend tests failed!
    exit /b %ERRORLEVEL%
)
cd ..

echo ==============================================
echo Build and verification process completed successfully!
echo ==============================================

endlocal
