# PowerShell script to create/update .env file from env.example
# Usage: .\scripts\create_env.ps1

$projectRoot = Split-Path -Parent $PSScriptRoot
$envPath = Join-Path $projectRoot ".env"
$examplePath = Join-Path $projectRoot "env.example"
$backupPath = Join-Path $projectRoot ".env.backup"

Write-Host "🔧 Creating/updating .env file..." -ForegroundColor Cyan

# Read existing .env values if it exists
$existingValues = @{}
if (Test-Path $envPath) {
    Write-Host "📖 Reading existing .env file..." -ForegroundColor Yellow
    Get-Content $envPath | ForEach-Object {
        $line = $_.Trim()
        if ($line -and -not $line.StartsWith("#") -and $line -match "^([^=]+)=(.*)$") {
            $key = $matches[1].Trim()
            $value = $matches[2].Trim()
            $existingValues[$key] = $value
        }
    }
    
    # Create backup
    Copy-Item $envPath $backupPath -Force
    Write-Host "✅ Created backup: $backupPath" -ForegroundColor Green
}

# Read example file
Write-Host "📖 Reading env.example..." -ForegroundColor Yellow
$exampleContent = Get-Content $examplePath -Raw

# Replace values in example with existing values
foreach ($key in $existingValues.Keys) {
    $value = $existingValues[$key]
    $pattern = "^($([regex]::Escape($key)))=.*$"
    $replacement = "$key=$value"
    $exampleContent = $exampleContent -replace $pattern, $replacement
}

# Write new .env file
Write-Host "✍️  Writing new .env file..." -ForegroundColor Yellow
Set-Content -Path $envPath -Value $exampleContent -Encoding UTF8

Write-Host ""
Write-Host "✅ Successfully created/updated .env file!" -ForegroundColor Green
Write-Host ""
Write-Host "📋 Summary:" -ForegroundColor Cyan
Write-Host "   - Preserved $($existingValues.Count) existing values"
Write-Host "   - Added all new configuration options from env.example"
Write-Host ""

if ($existingValues.Count -gt 0) {
    Write-Host "⚠️  Please review and update these important settings:" -ForegroundColor Yellow
    if (-not $existingValues.ContainsKey("DATABASE_URL") -or $existingValues["DATABASE_URL"] -match "user:password") {
        Write-Host "   - DATABASE_URL: Update with your PostgreSQL credentials" -ForegroundColor Yellow
    }
    if (-not $existingValues.ContainsKey("SECRET_KEY") -or $existingValues["SECRET_KEY"] -match "your-secret-key") {
        Write-Host "   - SECRET_KEY: Generate a secure key (python scripts/generate_secret_key.py)" -ForegroundColor Yellow
    }
    if (-not $existingValues.ContainsKey("REDIS_URL")) {
        Write-Host "   - REDIS_URL: Set if using RQ queue system (default: redis://localhost:6379/0)" -ForegroundColor Yellow
    }
} else {
    Write-Host "⚠️  IMPORTANT: Update these required settings:" -ForegroundColor Yellow
    Write-Host "   - DATABASE_URL: Your PostgreSQL connection string" -ForegroundColor Yellow
    Write-Host "   - SECRET_KEY: Generate a secure key (python scripts/generate_secret_key.py)" -ForegroundColor Yellow
    Write-Host "   - REDIS_URL: Redis connection (if using RQ)" -ForegroundColor Yellow
}













