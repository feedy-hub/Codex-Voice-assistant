param(
    [switch]$SkipCodexRegistration,
    [switch]$OpenSettings
)

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)

$PackageRoot = $PSScriptRoot
$HomeRoot = Join-Path $HOME ".codex-voice-brief"
$MarketplaceRoot = Join-Path $HomeRoot "marketplace"
$DefaultConfig = Join-Path $PackageRoot "plugins\codex-voice-brief\config\default.json"
$UserConfig = Join-Path $HomeRoot "config.json"
$InstallState = Join-Path $HomeRoot "install-state.json"

function Get-PythonCommand {
    $py = Get-Command py -ErrorAction SilentlyContinue
    if ($py) {
        & $py.Source -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3,9) else 1)"
        if ($LASTEXITCODE -eq 0) { return @{ Command = $py.Source; Prefix = @("-3") } }
    }
    $python = Get-Command python -ErrorAction SilentlyContinue
    if ($python) {
        & $python.Source -c "import sys; raise SystemExit(0 if sys.version_info >= (3,9) else 1)"
        if ($LASTEXITCODE -eq 0) { return @{ Command = $python.Source; Prefix = @() } }
    }
    return $null
}

function Test-CodexPluginCommand {
    param([string]$Path)
    if (-not $Path -or -not (Test-Path -LiteralPath $Path)) { return $false }
    try {
        & $Path plugin list --json *> $null
        return $LASTEXITCODE -eq 0
    } catch {
        return $false
    }
}

function Get-CodexCommand {
    $candidates = @()
    $userBin = Join-Path $env:LOCALAPPDATA "OpenAI\Codex\bin"
    if (Test-Path -LiteralPath $userBin) {
        $candidates += Get-ChildItem -LiteralPath $userBin -Recurse -File -Filter "codex.exe" -ErrorAction SilentlyContinue |
            Sort-Object LastWriteTime -Descending |
            Select-Object -ExpandProperty FullName
    }
    $candidates += Get-Command codex -All -ErrorAction SilentlyContinue |
        ForEach-Object { $_.Source }
    foreach ($candidate in @($candidates | Select-Object -Unique)) {
        if (Test-CodexPluginCommand $candidate) {
            return [pscustomobject]@{ Source = $candidate }
        }
    }
    return $null
}

Write-Host "[1/6] Checking Python and desktop UI support..." -ForegroundColor Cyan
$Python = Get-PythonCommand
if (-not $Python) {
    throw "Python 3.9 or newer was not found. Install the Windows Python build with Tcl/Tk support, then run install.cmd again."
}
if ($Python.Prefix.Count -gt 0) {
    & $Python.Command $Python.Prefix[0] -c "import tkinter; print('Python/Tkinter OK')"
} else {
    & $Python.Command -c "import tkinter; print('Python/Tkinter OK')"
}
if ($LASTEXITCODE -ne 0) {
    throw "Python was found, but Tkinter is unavailable. Reinstall Python and include Tcl/Tk and IDLE."
}

Write-Host "      Checking Edge neural TTS support..." -ForegroundColor DarkGray
if ($Python.Prefix.Count -gt 0) {
    & $Python.Command $Python.Prefix[0] -c "import edge_tts"
} else {
    & $Python.Command -c "import edge_tts"
}
if ($LASTEXITCODE -ne 0) {
    Write-Host "      Installing edge-tts 7.2.8 for the selected Python interpreter..." -ForegroundColor Cyan
    $EdgeInstallArgs = @("-m", "pip", "install", "edge-tts==7.2.8")
    if ($Python.Prefix.Count -gt 0) {
        & $Python.Command $Python.Prefix[0] @EdgeInstallArgs
    } else {
        & $Python.Command @EdgeInstallArgs
    }
    if ($LASTEXITCODE -ne 0) {
        Write-Host "      edge-tts installation failed; Windows SAPI fallback remains available." -ForegroundColor Yellow
    }
}

Write-Host "[2/6] Stopping an older avatar process if present..." -ForegroundColor Cyan
$PidFile = Join-Path $HomeRoot "avatar.pid"
if (Test-Path $PidFile) {
    try {
        $OldPid = [int](Get-Content $PidFile -Raw)
        if ($OldPid -gt 0) { Stop-Process -Id $OldPid -Force -ErrorAction SilentlyContinue }
    } catch {}
    Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
}

Write-Host "[3/6] Installing local marketplace files..." -ForegroundColor Cyan
New-Item -ItemType Directory -Force -Path $HomeRoot | Out-Null
if (Test-Path $MarketplaceRoot) { Remove-Item -Recurse -Force $MarketplaceRoot }
New-Item -ItemType Directory -Force -Path $MarketplaceRoot | Out-Null
Copy-Item -Recurse -Force (Join-Path $PackageRoot ".agents") $MarketplaceRoot
Copy-Item -Recurse -Force (Join-Path $PackageRoot "plugins") $MarketplaceRoot

if (-not (Test-Path $UserConfig)) {
    Copy-Item -Force $DefaultConfig $UserConfig
    Write-Host "Created configuration: $UserConfig"
} else {
    Write-Host "Preserved existing configuration: $UserConfig"
    Write-Host "New Avatar Edition options will be merged automatically." -ForegroundColor DarkGray
}
New-Item -ItemType Directory -Force -Path (Join-Path $HomeRoot "avatars") | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $HomeRoot "briefs") | Out-Null

if ($SkipCodexRegistration) {
    @{ marketplaceRoot = $MarketplaceRoot; installedPath = (Join-Path $MarketplaceRoot "plugins\codex-voice-brief"); installedAt = (Get-Date).ToString("o"); standaloneOnly = $true } |
        ConvertTo-Json | Set-Content -Encoding UTF8 $InstallState
    Write-Host "[4/6] Codex registration skipped." -ForegroundColor Yellow
    Write-Host "[5/6] Standalone avatar and configuration tools are ready." -ForegroundColor Green
    Write-Host "[6/6] Run configure.cmd, then register the marketplace later." -ForegroundColor Yellow
    exit 0
}

Write-Host "[4/6] Registering the local marketplace with Codex..." -ForegroundColor Cyan
$codex = Get-CodexCommand
if (-not $codex) {
    throw "The codex command was not found. Install or update Codex CLI, or run: powershell -ExecutionPolicy Bypass -File .\install.ps1 -SkipCodexRegistration"
}

$marketOutput = & $codex.Source plugin marketplace add $MarketplaceRoot --json 2>&1
if ($LASTEXITCODE -ne 0) { throw "Marketplace registration failed: $marketOutput" }
$market = $marketOutput | ConvertFrom-Json
$marketplaceName = $market.marketplaceName
if (-not $marketplaceName) { $marketplaceName = "codex-voice-brief-local" }

Write-Host "[5/6] Installing Codex Voice Brief Avatar..." -ForegroundColor Cyan
try {
    $listOutput = & $codex.Source plugin list --json 2>$null
    if ($LASTEXITCODE -eq 0 -and $listOutput) {
        $list = $listOutput | ConvertFrom-Json
        $existing = @($list.installed | Where-Object { $_.name -eq "codex-voice-brief" })
        foreach ($item in $existing) {
            $id = "codex-voice-brief@$($item.marketplaceName)"
            & $codex.Source plugin remove $id --json 2>$null | Out-Null
        }
    }
} catch {
    Write-Host "Could not inspect an older installation; continuing." -ForegroundColor Yellow
}

$pluginOutput = & $codex.Source plugin add "codex-voice-brief@$marketplaceName" --json 2>&1
if ($LASTEXITCODE -ne 0) { throw "Plugin installation failed: $pluginOutput" }
$plugin = $pluginOutput | ConvertFrom-Json
$installedPath = $plugin.installedPath
if (-not $installedPath) { $installedPath = Join-Path $MarketplaceRoot "plugins\codex-voice-brief" }

@{
    marketplaceName = $marketplaceName
    marketplaceRoot = $MarketplaceRoot
    installedPath = $installedPath
    pluginVersion = "2.1.1"
    installedAt = (Get-Date).ToString("o")
} | ConvertTo-Json | Set-Content -Encoding UTF8 $InstallState

Write-Host "[6/6] Installation complete." -ForegroundColor Green
Write-Host ""
Write-Host "IMPORTANT: Restart Codex, open /hooks, and trust the Codex Voice Brief Avatar hooks." -ForegroundColor Yellow
Write-Host "Then run configure.cmd to choose the built-in theme or import a custom avatar ZIP."
Write-Host "Run test-avatar.cmd and test-voice.cmd for local verification."
Write-Host "Configuration: $UserConfig"
Write-Host "Avatar packs: $(Join-Path $HomeRoot 'avatars')"
Write-Host "Brief archive: $(Join-Path $HomeRoot 'briefs')"

if ($OpenSettings) {
    & (Join-Path $PackageRoot "configure.ps1")
}
