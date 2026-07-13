$ErrorActionPreference = "Stop"
$HomeRoot = Join-Path $HOME ".codex-voice-brief"
$StatePath = Join-Path $HomeRoot "install-state.json"
$PluginPath = Join-Path $PSScriptRoot "plugins\codex-voice-brief"
if (Test-Path $StatePath) {
    try { $state = Get-Content $StatePath -Raw | ConvertFrom-Json; if ($state.installedPath -and (Test-Path $state.installedPath)) { $PluginPath = $state.installedPath } } catch {}
}
$ScriptPath = Join-Path $PluginPath "scripts\test_actions.py"
if (Get-Command py -ErrorAction SilentlyContinue) { & py -3 $ScriptPath cycle }
elseif (Get-Command python -ErrorAction SilentlyContinue) { & python $ScriptPath cycle }
else { throw "Python 3 was not found." }
