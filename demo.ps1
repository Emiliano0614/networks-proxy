# Runs the report demo step by step, pausing after each step for a screenshot.
# Run from anywhere:  powershell -ExecutionPolicy Bypass -File .\demo.ps1
# Needs: Docker running with backend1-3 created (docker compose up -d --build), python on PATH.

$ErrorActionPreference = "Stop"
$root    = $PSScriptRoot
$config  = Join-Path $root "proxy\config.json"
$logFile = Join-Path $root "demo-proxy.log"
$errFile = Join-Path $root "demo-proxy.err.log"
$url     = "http://localhost:8080/"
$total   = 8
$proxy   = $null
$logMark = 0
$originalConfig = Get-Content $config -Raw

function Show-Header($n, $title) {
    Write-Host ""
    Write-Host ("=" * 70) -ForegroundColor Cyan
    Write-Host "=== STEP $n of ${total}: $title ===" -ForegroundColor Cyan
    Write-Host ("=" * 70) -ForegroundColor Cyan
    Write-Host ""
}

function Wait-Screenshot($n) {
    Write-Host ""
    Write-Host ">>> SCREENSHOT NOW: press Win+Shift+S, drag over the output, save as step$n.png. Then press Enter to continue." -ForegroundColor Yellow
    [void](Read-Host)
}

function Test-ProxyPort {
    try { (New-Object Net.Sockets.TcpClient("127.0.0.1", 8080)).Close(); return $true } catch { return $false }
}

function Set-Cache($on) {
    $value = if ($on) { "true" } else { "false" }
    $text = $originalConfig -replace '"cache"\s*:\s*(true|false)', "`"cache`": $value"
    [IO.File]::WriteAllText($config, $text)  # no BOM, so json.load can read it
}

function Start-Proxy($cacheOn) {
    Set-Cache $cacheOn
    # Each start overwrites the log file, so the log mark starts again at 0.
    $script:proxy = Start-Process python -ArgumentList "-u", "proxy\server.py" -WorkingDirectory $root `
        -RedirectStandardOutput $logFile -RedirectStandardError $errFile -NoNewWindow -PassThru
    $script:logMark = 0
    for ($i = 0; $i -lt 50 -and -not (Test-ProxyPort); $i++) { Start-Sleep -Milliseconds 200 }
    if (-not (Test-ProxyPort)) { throw "Proxy did not start. See $errFile" }
    Write-Host "[demo] proxy started (cache $(if ($cacheOn) {'ON'} else {'OFF'})), PID $($proxy.Id), log: $logFile" -ForegroundColor DarkGray
}

function Stop-Proxy {
    if ($script:proxy -and -not $script:proxy.HasExited) {
        Stop-Process -Id $script:proxy.Id -Force
        $script:proxy.WaitForExit()
        Write-Host "[demo] proxy stopped" -ForegroundColor DarkGray
    }
    $script:proxy = $null
}

function Skip-Log {
    $script:logMark = @(Get-Content $logFile).Count
}

function Show-Log {
    Start-Sleep -Milliseconds 300  # let the proxy finish writing its last line
    $lines = @(Get-Content $logFile)
    Write-Host ""
    Write-Host "--- proxy log (demo-proxy.log) ---" -ForegroundColor Green
    $lines | Select-Object -Skip $script:logMark | ForEach-Object { Write-Host $_ }
    $script:logMark = $lines.Count
}

function Send-Requests($count) {
    for ($i = 1; $i -le $count; $i++) {
        Write-Host "--- request $i ---" -ForegroundColor Green
        curl.exe -s -i $url
        Write-Host ""
    }
}

if (Test-ProxyPort) { throw "Port 8080 is already in use. Stop the running proxy first." }

try {
    Start-Proxy $false

    Show-Header 1 "Three backends running in Docker"
    docker ps --filter "name=backend"
    Wait-Screenshot 1

    Show-Header 2 "Round-robin rotation"
    Skip-Log
    Send-Requests 6
    Show-Log
    Wait-Screenshot 2

    Show-Header 3 "Load test: 300 requests"
    python (Join-Path $root "tests\load_test.py") 300
    Skip-Log
    Wait-Screenshot 3

    Show-Header 4 "Backend B goes down: traffic goes only to A and C"
    Skip-Log
    docker stop backend2
    Write-Host "[demo] waiting 4s for the health check..." -ForegroundColor DarkGray
    Start-Sleep -Seconds 4
    Send-Requests 6
    Show-Log
    Wait-Screenshot 4

    Show-Header 5 "All backends down: proxy returns 502"
    docker stop backend1 backend3
    Write-Host "[demo] waiting 4s for the health check..." -ForegroundColor DarkGray
    Start-Sleep -Seconds 4
    Skip-Log
    Send-Requests 1
    Wait-Screenshot 5

    Show-Header 6 "Backends restarted: health check marks them UP"
    Skip-Log
    docker start backend1 backend2 backend3
    Write-Host "[demo] waiting 5s for the health check..." -ForegroundColor DarkGray
    Start-Sleep -Seconds 5
    docker ps --filter "name=backend"
    Show-Log
    Wait-Screenshot 6

    Show-Header 7 "Cache ON: first request MISS, then HIT HIT"
    Stop-Proxy
    Start-Proxy $true
    Skip-Log
    Send-Requests 3
    Show-Log
    Wait-Screenshot 7

    Show-Header 8 "Cache OFF again and clean up"
    Stop-Proxy
    Start-Proxy $false
    Skip-Log
    Send-Requests 1
    Show-Log
    Stop-Proxy
    [IO.File]::WriteAllText($config, $originalConfig)
    Write-Host "[demo] config.json restored, proxy stopped. Demo finished." -ForegroundColor DarkGray
    Wait-Screenshot 8
}
finally {
    # Also runs on Ctrl+C or an error: never leave the proxy running or the cache flag changed.
    Stop-Proxy
    [IO.File]::WriteAllText($config, $originalConfig)
}
