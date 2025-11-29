# PowerShell script to start all three RQ workers
# Usage: .\scripts\start_workers.ps1

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Starting All RQ Workers" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Check if Redis is accessible
Write-Host "Checking Redis connection..." -ForegroundColor Yellow
try {
    $redisTest = python -c "import redis; r = redis.Redis(host='localhost', port=6379, db=0); r.ping(); print('OK')" 2>&1
    if ($LASTEXITCODE -ne 0) {
        Write-Host "ERROR: Cannot connect to Redis!" -ForegroundColor Red
        Write-Host "Please ensure Redis is running:" -ForegroundColor Yellow
        Write-Host "  - On WSL: sudo service redis-server start" -ForegroundColor Yellow
        Write-Host "  - On Linux: sudo systemctl start redis" -ForegroundColor Yellow
        Write-Host "  - On macOS: brew services start redis" -ForegroundColor Yellow
        exit 1
    }
    Write-Host "✓ Redis connection OK" -ForegroundColor Green
} catch {
    Write-Host "ERROR: Cannot connect to Redis!" -ForegroundColor Red
    exit 1
}

Write-Host ""

# Define all three queues
$queues = @("fannie_mae", "housingwire", "reggora")

Write-Host "Starting workers for all queues:" -ForegroundColor Cyan
foreach ($queue in $queues) {
    Write-Host "  - $queue" -ForegroundColor White
}

Write-Host ""

# Start workers in separate windows so we can see output and errors
$processes = @()
foreach ($queue in $queues) {
    Write-Host "Starting worker for queue: $queue..." -ForegroundColor Yellow
    
    # Start in a new window so we can see output and errors
    $process = Start-Process python -ArgumentList "-m", "app.workers.worker", $queue -PassThru -WindowStyle Normal
    $processes += $process
    
    Write-Host "  ✓ Worker started (PID: $($process.Id))" -ForegroundColor Green
    Write-Host "  Window opened - check for any errors" -ForegroundColor Cyan
    Start-Sleep -Seconds 2
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "All Workers Started Successfully!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Workers are now processing jobs from the queues." -ForegroundColor White
Write-Host "Each worker has its own window - check them for output." -ForegroundColor White
Write-Host ""
Write-Host "Monitor logs:" -ForegroundColor Yellow
Write-Host "  - Worker startup: logs/app.log" -ForegroundColor White
Write-Host "  - Job execution: logs/scraper.log" -ForegroundColor White
Write-Host "  - Errors: logs/error.log" -ForegroundColor White
Write-Host ""
Write-Host "To stop workers, close their windows or press Ctrl+C in each window." -ForegroundColor Yellow
Write-Host ""

# Wait a moment to see if any workers crash immediately
Start-Sleep -Seconds 3

# Check if any workers have already exited
$failed = @()
foreach ($proc in $processes) {
    if ($proc.HasExited) {
        $failed += $proc
        Write-Host "⚠ Worker (PID: $($proc.Id)) has exited with code: $($proc.ExitCode)" -ForegroundColor Red
    }
}

if ($failed.Count -gt 0) {
    Write-Host ""
    Write-Host "Some workers failed to start. Check the worker windows for error messages." -ForegroundColor Red
    Write-Host "Common issues:" -ForegroundColor Yellow
    Write-Host "  - Redis not running" -ForegroundColor White
    Write-Host "  - Database connection issues" -ForegroundColor White
    Write-Host "  - Missing environment variables" -ForegroundColor White
    Write-Host ""
}

Write-Host "Workers are running. Press any key to exit this script (workers will continue running)..." -ForegroundColor Cyan
$null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
