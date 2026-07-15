param([switch]$RemoveData)

$ErrorActionPreference = "Continue"
$HomeRoot = Join-Path $HOME ".codex-voice-brief"
$StatePath = Join-Path $HomeRoot "install-state.json"
$marketplaceName = "codex-voice-brief-local"
if (Test-Path $StatePath) {
    try {
        $state = Get-Content -Raw -Encoding UTF8 $StatePath | ConvertFrom-Json
        if ($state.marketplaceName) { $marketplaceName = $state.marketplaceName }
    } catch {}
}

$PidFile = Join-Path $HomeRoot "avatar.pid"
if (Test-Path $PidFile) {
    try {
        $AvatarPid = [int](Get-Content $PidFile -Raw)
        if ($AvatarPid -gt 0) {
            $AvatarState = Join-Path $HomeRoot "avatar-state.json"
            @{
                status = "__exit__"
                title = "Codex Assistant"
                text = ""
                updated_at = [DateTimeOffset]::Now.ToUnixTimeMilliseconds() / 1000
            } | ConvertTo-Json | Set-Content -LiteralPath $AvatarState -Encoding UTF8

            $Deadline = (Get-Date).AddSeconds(2)
            while ((Get-Date) -lt $Deadline -and (Get-Process -Id $AvatarPid -ErrorAction SilentlyContinue)) {
                Start-Sleep -Milliseconds 100
            }
            $AvatarProcess = Get-CimInstance Win32_Process -Filter "ProcessId = $AvatarPid" -ErrorAction SilentlyContinue
            if ($AvatarProcess -and $AvatarProcess.CommandLine -like "*codex-voice-brief*avatar_app.py*") {
                Stop-Process -Id $AvatarPid -Force -ErrorAction SilentlyContinue
            }
        }
    } catch {}
    Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
}

$codex = Get-Command codex -ErrorAction SilentlyContinue
if ($codex) {
    & $codex.Source plugin remove "codex-voice-brief@$marketplaceName" --json 2>$null | Out-Null
    & $codex.Source plugin marketplace remove $marketplaceName --json 2>$null | Out-Null
}

$marketplace = Join-Path $HomeRoot "marketplace"
if (Test-Path $marketplace) { Remove-Item -Recurse -Force $marketplace }
if (Test-Path $StatePath) { Remove-Item -Force $StatePath }

if ($RemoveData) {
    if (Test-Path $HomeRoot) { Remove-Item -Recurse -Force $HomeRoot }
    Write-Host "Plugin, avatar packs, configuration, and saved briefs were removed." -ForegroundColor Green
} else {
    Write-Host "Plugin removed. Avatar packs, configuration, and briefs were preserved at $HomeRoot" -ForegroundColor Green
}
