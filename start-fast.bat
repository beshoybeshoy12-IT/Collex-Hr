@echo off
REM ============================================================
REM  HR Collex - fast mode (production build of the frontend)
REM  Much faster and lighter than start.bat (next dev), which
REM  compiles every page on demand and uses 1.5+ GB of RAM.
REM
REM  start-fast.bat           -> builds once (first run), then serves
REM  start-fast.bat rebuild   -> rebuild after changing frontend code
REM ============================================================

set API_URL=http://localhost:8055/api/v1

echo Starting Backend on port 8055...
start "HR Collex - Backend" cmd /k "call venv\Scripts\activate.bat && python manage.py runserver 0.0.0.0:8055"

cd frontend
if /I "%1"=="rebuild" goto build
if exist ".next\BUILD_ID" goto serve

:build
echo Building frontend (one time, takes a minute or two)...
set NEXT_PUBLIC_API_URL=%API_URL%
call npx next build
if errorlevel 1 (
  echo Frontend build failed.
  pause
  exit /b 1
)

:serve
echo Starting Frontend on port 3055...
start "HR Collex - Frontend" cmd /k "npx next start -p 3055"
cd ..

echo ==========================================================
echo  [+] Backend:  http://localhost:8055/api/docs/
echo  [+] Mobile app (same Wi-Fi): http://THIS-PC-IP:8055  (ipconfig shows the IPv4)
echo  [+] Frontend: http://localhost:3055
echo  Celery is not started: it needs Redis (see docs\CHANGES.md).
echo ==========================================================
pause
