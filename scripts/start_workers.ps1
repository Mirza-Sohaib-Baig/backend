# PowerShell script to start all three RQ workers
# Usage: .\scripts\start_workers.ps1
#        or from project root: .\scripts\start_workers.ps1

# Change to script directory's parent (project root) to ensure relative paths work
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$projectRoot = Split-Path -Parent $scriptDir
Push-Location $projectRoot

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Starting All RQ Workers" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Project root: $projectRoot" -ForegroundColor Gray
Write-Host ""

# Detect Python executable - prefer the active Python (from activated venv if available)
# Check if python command points to a venv (common when venv is activated)
$pythonExe = "python"
$pythonPath = (Get-Command python -ErrorAction SilentlyContinue).Source
if ($pythonPath -and $pythonPath -like "*venv*") {
    $pythonExe = "python"
    Write-Host "Using active Python from virtual environment: $pythonPath" -ForegroundColor Cyan
} elseif (Test-Path "venv\Scripts\python.exe") {
    $pythonExe = "venv\Scripts\python.exe"
    Write-Host "Using virtual environment Python: $pythonExe" -ForegroundColor Cyan
} elseif (Test-Path ".venv\Scripts\python.exe") {
    $pythonExe = ".venv\Scripts\python.exe"
    Write-Host "Using virtual environment Python: $pythonExe" -ForegroundColor Cyan
} else {
    Write-Host "Using system Python (consider using a virtual environment)" -ForegroundColor Yellow
}

# Show which Python we're using
$actualPython = (Get-Command $pythonExe -ErrorAction SilentlyContinue).Source
if ($actualPython) {
    Write-Host "Python path: $actualPython" -ForegroundColor Gray
}

# Check if required Python packages are installed
Write-Host "Checking Python dependencies..." -ForegroundColor Yellow
try {
    # Use a more robust check - capture both stdout and stderr, check the output
    $rqCheck = & $pythonExe -c "import rq; print('OK')" 2>&1
    $checkOutput = $rqCheck -join "`n"
    
    # Check if the output contains "OK" (success) or if there was an import error
    if ($LASTEXITCODE -ne 0 -or $checkOutput -notmatch "OK" -or $checkOutput -match "ModuleNotFoundError|ImportError") {
        Write-Host "ERROR: Required package 'rq' is not installed in the current environment!" -ForegroundColor Red
        Write-Host "Python executable: $pythonExe" -ForegroundColor Gray
        Write-Host "Error output: $checkOutput" -ForegroundColor Red
        Write-Host ""
        Write-Host "Would you like to install the required packages now? (Y/N)" -ForegroundColor Yellow
        $response = Read-Host
        if ($response -eq "Y" -or $response -eq "y" -or $response -eq "yes") {
            Write-Host "Installing rq and redis..." -ForegroundColor Cyan
            & $pythonExe -m pip install rq redis
            if ($LASTEXITCODE -eq 0) {
                Write-Host "✓ Packages installed successfully!" -ForegroundColor Green
                Write-Host "Re-checking dependencies..." -ForegroundColor Cyan
                # Re-check
                $rqCheck2 = & $pythonExe -c "import rq; print('OK')" 2>&1
                $checkOutput2 = $rqCheck2 -join "`n"
                if ($checkOutput2 -match "OK" -and $checkOutput2 -notmatch "ModuleNotFoundError|ImportError") {
                    Write-Host "✓ Python dependencies OK" -ForegroundColor Green
                } else {
                    Write-Host "ERROR: Installation may have failed. Please install manually:" -ForegroundColor Red
                    Write-Host "  & $pythonExe -m pip install -r requirements.txt" -ForegroundColor Yellow
                    Write-Host ""
                    Write-Host "Press any key to exit..." -ForegroundColor Yellow
                    $null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
                    exit 1
                }
            } else {
                Write-Host "ERROR: Failed to install packages. Please install manually:" -ForegroundColor Red
                Write-Host "  & $pythonExe -m pip install -r requirements.txt" -ForegroundColor Yellow
                Write-Host ""
                Write-Host "Press any key to exit..." -ForegroundColor Yellow
                $null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
                exit 1
            }
        } else {
            Write-Host "Please install dependencies manually:" -ForegroundColor Yellow
            Write-Host "  & $pythonExe -m pip install -r requirements.txt" -ForegroundColor Yellow
            Write-Host "  or" -ForegroundColor Yellow
            Write-Host "  & $pythonExe -m pip install rq redis" -ForegroundColor Yellow
            Write-Host ""
            Write-Host "Press any key to exit..." -ForegroundColor Yellow
            $null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
            exit 1
        }
    } else {
        Write-Host "✓ Python dependencies OK" -ForegroundColor Green
    }
} catch {
    Write-Host "ERROR: Cannot check Python dependencies!" -ForegroundColor Red
    Write-Host "Error: $_" -ForegroundColor Gray
    Write-Host "Please ensure Python is accessible and try installing:" -ForegroundColor Yellow
    Write-Host "  & $pythonExe -m pip install rq redis" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "Press any key to exit..." -ForegroundColor Yellow
    $null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
    exit 1
}

# Check if Redis is accessible
Write-Host "Checking Redis connection..." -ForegroundColor Yellow
try {
    $redisTest = & $pythonExe -c "import redis; r = redis.Redis(host='localhost', port=6379, db=0); r.ping(); print('OK')" 2>&1
    $redisOutput = $redisTest -join "`n"
    if ($LASTEXITCODE -ne 0 -or $redisOutput -notmatch "OK") {
        Write-Host "ERROR: Cannot connect to Redis!" -ForegroundColor Red
        Write-Host "Error output: $redisOutput" -ForegroundColor Red
        Write-Host "Please ensure Redis is running:" -ForegroundColor Yellow
        Write-Host "  - On WSL: sudo service redis-server start" -ForegroundColor Yellow
        Write-Host "  - On Linux: sudo systemctl start redis" -ForegroundColor Yellow
        Write-Host "  - On macOS: brew services start redis" -ForegroundColor Yellow
        Write-Host "  - On Windows: Start Redis service or use Docker" -ForegroundColor Yellow
        Write-Host ""
        Write-Host "Press any key to exit..." -ForegroundColor Yellow
        $null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
        exit 1
    }
    Write-Host "✓ Redis connection OK" -ForegroundColor Green
} catch {
    Write-Host "ERROR: Cannot check Redis connection!" -ForegroundColor Red
    Write-Host "Error: $_" -ForegroundColor Gray
    Write-Host ""
    Write-Host "Press any key to exit..." -ForegroundColor Yellow
    $null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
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
    
    try {
        # Start in a new window so we can see output and errors
        # Use the same Python executable we checked dependencies with
        # Set working directory to project root so imports work correctly
        # Add -u flag for unbuffered output so errors show immediately
        $process = Start-Process $pythonExe -ArgumentList "-u", "-m", "app.workers.worker", $queue -PassThru -WindowStyle Normal -WorkingDirectory $projectRoot -NoNewWindow:$false
        $processes += $process
        
        Write-Host "  ✓ Worker started (PID: $($process.Id))" -ForegroundColor Green
        Write-Host "  Window opened - check for any errors" -ForegroundColor Cyan
        Start-Sleep -Seconds 2
    } catch {
        Write-Host "  ✗ Failed to start worker for queue: $queue" -ForegroundColor Red
        Write-Host "  Error: $_" -ForegroundColor Red
    }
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
    Write-Host "  - Missing Python packages (rq, redis) - run: pip install -r requirements.txt" -ForegroundColor White
    Write-Host "  - Redis not running" -ForegroundColor White
    Write-Host "  - Database connection issues" -ForegroundColor White
    Write-Host "  - Missing environment variables" -ForegroundColor White
    Write-Host "  - Import errors in worker code" -ForegroundColor White
    Write-Host ""
    Write-Host "To see detailed error messages, check the worker windows that opened." -ForegroundColor Yellow
    Write-Host "You can also check the logs:" -ForegroundColor Yellow
    Write-Host "  - logs/app.log" -ForegroundColor White
    Write-Host "  - logs/error.log" -ForegroundColor White
    Write-Host ""
    Write-Host "Press any key to continue..." -ForegroundColor Yellow
    $null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
}

Write-Host "Workers are running. Press any key to stop all workers and exit..." -ForegroundColor Cyan
$null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")

# Cleanup: Stop all worker processes
Write-Host ""
Write-Host "Stopping all workers..." -ForegroundColor Yellow
$stopped = 0
foreach ($proc in $processes) {
    if (-not $proc.HasExited) {
        try {
            Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
            $stopped++
            Write-Host "  ✓ Stopped worker (PID: $($proc.Id))" -ForegroundColor Green
        } catch {
            Write-Host "  ⚠ Could not stop worker (PID: $($proc.Id)): $_" -ForegroundColor Yellow
        }
    } else {
        Write-Host "  - Worker (PID: $($proc.Id)) already stopped" -ForegroundColor Gray
    }
}

if ($stopped -gt 0) {
    Write-Host ""
    Write-Host "✓ Stopped $stopped worker(s)" -ForegroundColor Green
} else {
    Write-Host ""
    Write-Host "No active workers to stop" -ForegroundColor Gray
}

# Restore original directory
Pop-Location
