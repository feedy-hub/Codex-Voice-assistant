$ErrorActionPreference = "Stop"
$PluginScripts = Join-Path $PSScriptRoot "plugins\codex-voice-brief\scripts"
$env:PYTHONPATH = $PluginScripts
if (Get-Command py -ErrorAction SilentlyContinue) {
    & py -3 -m compileall -q $PluginScripts (Join-Path $PSScriptRoot "tests")
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & py -3 -m unittest discover -s (Join-Path $PSScriptRoot "tests") -v
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & py -3 (Join-Path $PluginScripts "avatar_app.py") --self-test
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    & python -m compileall -q $PluginScripts (Join-Path $PSScriptRoot "tests")
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & python -m unittest discover -s (Join-Path $PSScriptRoot "tests") -v
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & python (Join-Path $PluginScripts "avatar_app.py") --self-test
} else {
    throw "Python not found"
}
exit $LASTEXITCODE
