$ErrorActionPreference = "Stop"
$HomeRoot = Join-Path $HOME ".codex-voice-brief"
$StatePath = Join-Path $HomeRoot "install-state.json"
$PluginPath = Join-Path $PSScriptRoot "plugins\codex-voice-brief"
if (Test-Path $StatePath) {
    try {
        $state = Get-Content $StatePath -Raw | ConvertFrom-Json
        if ($state.installedPath -and (Test-Path $state.installedPath)) { $PluginPath = $state.installedPath }
    } catch {}
}
$ScriptPath = Join-Path $PluginPath "scripts\configure_gui.py"
$ConfigPath = Join-Path $HomeRoot "config.json"
try {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        & py -3 $ScriptPath
    } elseif (Get-Command python -ErrorAction SilentlyContinue) {
        & python $ScriptPath
    } else {
        throw "Python not found"
    }
    if ($LASTEXITCODE -ne 0) { throw "Settings UI exited with code $LASTEXITCODE" }
} catch {
    Write-Host "Could not open the graphical settings window: $($_.Exception.Message)" -ForegroundColor Yellow
    if (Test-Path $ConfigPath) { Start-Process notepad.exe $ConfigPath }
}
