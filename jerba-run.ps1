# Eén commando voor de lokale demo: .\jerba start | stop | status [-Ollama] [-Fresh]
param(
    [Parameter(Position = 0)][ValidateSet("start", "stop", "status")][string]$Command = "start",
    [switch]$Ollama,          # echte lokale modelbeslissingen via Ollama in plaats van de mock
    [switch]$NoBrowser,       # open de browser niet automatisch
    [switch]$Fresh,         # begin met een nieuwe wereld (verwijdert de database van deze demo)
    [string]$Model = "qwen3:8b",
    [int]$Steps = 3600,
    [double]$Delay = 1,
    [int]$Port = 8765
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$env:PYTHONPATH = "$PSScriptRoot\src"
$env:UV_CACHE_DIR = "$PSScriptRoot\data\uv-cache"

$name = if ($Ollama) { "ollama" } else { "demo" }   # mock en Ollama delen nooit een database
$db = "data/m3a/$name.sqlite3"
New-Item -ItemType Directory -Force "data/m3a" | Out-Null

function Get-JerbaProcess {
    Get-CimInstance Win32_Process | Where-Object {
        $_.CommandLine -like "*jerba.cli*" -and $_.ProcessId -ne $PID
    }
}

function Stop-Jerba {
    $found = @(Get-JerbaProcess)
    foreach ($p in $found) { Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue }
    if ($found.Count) { Write-Host "Gestopt ($($found.Count) processen). Opnieuw starten hervat bij de laatste opgeslagen tick." }
    else { Write-Host "Er draait niets." }
}

switch ($Command) {
    "stop" { Stop-Jerba }
    "status" {
        $found = @(Get-JerbaProcess)
        if ($found.Count) { Write-Host "Draait: $($found.Count) processen. Kijker: http://127.0.0.1:$Port/" }
        else { Write-Host "Er draait niets." }
    }
    "start" {
        Stop-Jerba
        if ($Fresh) { Remove-Item "data/m3a/$name.sqlite3*" -Force -ErrorAction SilentlyContinue }
        $base = @("run", "python", "-m", "jerba.cli", "--db", $db)
        $sim = $base + @("--config", "config/m2c_demo.json", "run", "--steps", $Steps, "--delay", $Delay)
        if ($Ollama) { $sim += @("--provider", "ollama", "--model", $Model) }
        Start-Process uv -ArgumentList $sim -WindowStyle Hidden `
            -RedirectStandardOutput "data/m3a/$name.log" -RedirectStandardError "data/m3a/$name.err.log"
        for ($i = 0; $i -lt 60 -and -not (Test-Path $db); $i++) { Start-Sleep -Milliseconds 500 }
        if (-not (Test-Path $db)) { throw "Simulatie startte niet; zie data/m3a/$name.err.log" }
        Start-Sleep -Seconds 1
        Start-Process uv -ArgumentList ($base + @("viewer", "--port", $Port)) -WindowStyle Hidden `
            -RedirectStandardOutput "data/m3a/viewer.log" -RedirectStandardError "data/m3a/viewer.err.log"
        Start-Sleep -Seconds 2
        if (-not $NoBrowser) { Start-Process "http://127.0.0.1:$Port/" }
        Write-Host "Draait op de achtergrond ($name). Stoppen: .\jerba stop   Logboek: data/m3a/$name.log"
    }
}
