# Start Backend
Start-Process powershell -ArgumentList "-NoExit", "-Command", "python manage.py runserver" -WindowStyle Normal

# Start Frontend
Start-Process powershell -ArgumentList "-NoExit", "-Command", "npm run dev" -WorkingDirectory "$PSScriptRoot\frontend" -WindowStyle Normal

# Start Celery Worker
Start-Process powershell -ArgumentList "-NoExit", "-Command", "python -m celery -A config worker -l info --pool=solo" -WindowStyle Normal

Clear-Host
Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "🚀 HR Collex System is Starting Up!" -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "  [+] Backend:  Django (Port 8000)" -ForegroundColor Green
Write-Host "  [+] Frontend: Next.js (Port 3000)" -ForegroundColor Green
Write-Host "  [+] Celery:   Worker (pool=solo)" -ForegroundColor Green
Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "All windows should be opening now. Check your taskbar." -ForegroundColor White
