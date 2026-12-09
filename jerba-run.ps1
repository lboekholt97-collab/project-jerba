# Eén commando voor de lokale demo: .\jerba start | stop | status | clean | assets [-World <naam>] [-Ollama] [-Fresh]
param(
    [Parameter(Position = 0)][ValidateSet("start", "stop", "status", "clean", "assets")][string]$Command = "start",
    [string]$World = "buurt",      # een bestand in config/worlds (zonder .json) of config/private
    [switch]$Ollama,          # echte lokale modelbeslissingen via Ollama in plaats van de mock
    [switch]$NoBrowser,       # open de browser niet automatisch
    [switch]$Fresh,           # begin opnieuw: verwijdert alleen de database van deze wereld en provider
    [string]$Model = "qwen3:8b",
    [int]$Steps = 3600,
    [double]$Delay = 1,
    [int]$Port = 8765,
    [string]$Init             # assets: maak de map voor deze inwoner-id aan (config/private/inhabitants)
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$env:PYTHONPATH = "$PSScriptRoot\src"
$env:UV_CACHE_DIR = "$PSScriptRoot\data\uv-cache"

# Wereld en provider zijn losse keuzes; elke combinatie krijgt een eigen map en database.
$config = @("config/worlds/$World.json", "config/private/$World.json") | Where-Object { Test-Path $_ } | Select-Object -First 1
$provider = if ($Ollama) { "ollama" } else { "mock" }
$run = "data/runs/$World-$provider"
$db = "$run/world.sqlite3"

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
        Write-Host "Opgeslagen werelden:"; Get-ChildItem data/runs -Directory -ErrorAction SilentlyContinue | ForEach-Object { "  $($_.Name)" }
    }
    "clean" {
        # Alleen testuitvoer; werelden in data/runs en proeven in data/trials blijven staan.
        Get-ChildItem data/tmp -Force -ErrorAction SilentlyContinue | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
        Write-Host "data/tmp is leeggemaakt."
    }
    "assets" {
        # Verwerkt plaatjes uit elke inbox (gedeeld en per inwoner); zie docs/milestones/ASSETS.md.
        if ($Init) { uv run python -m jerba.tools.assets init $Init }
        else { uv run python -m jerba.tools.assets }
        Write-Host "Herlaad de kijker om de nieuwe plaatjes te zien."
    }
    "start" {
        if (-not $config) { throw "Onbekende wereld '$World'. Kies een bestand uit config/worlds of config/private." }
        Stop-Jerba
        New-Item -ItemType Directory -Force $run | Out-Null
        if ($Fresh) { Remove-Item "$db*" -Force -ErrorAction SilentlyContinue }
        $base = @("run", "python", "-m", "jerba.cli", "--db", $db)
        $sim = $base + @("--config", $config, "run", "--steps", $Steps, "--delay", $Delay)
        if ($Ollama) { $sim += @("--provider", "ollama", "--model", $Model) }
        Start-Process uv -ArgumentList $sim -WindowStyle Hidden `
            -RedirectStandardOutput "$run/sim.log" -RedirectStandardError "$run/sim.err.log"
        for ($i = 0; $i -lt 60 -and -not (Test-Path $db); $i++) { Start-Sleep -Milliseconds 500 }
        if (-not (Test-Path $db)) { throw "Simulatie startte niet; zie $run/sim.err.log" }
        Start-Sleep -Seconds 1
        Start-Process uv -ArgumentList ($base + @("viewer", "--port", $Port)) -WindowStyle Hidden `
            -RedirectStandardOutput "$run/viewer.log" -RedirectStandardError "$run/viewer.err.log"
        Start-Sleep -Seconds 2
        if (-not $NoBrowser) { Start-Process "http://127.0.0.1:$Port/" }
        Write-Host "Draait op de achtergrond ($World, $provider). Stoppen: .\jerba stop   Logboek: $run/sim.log"
    }
}
