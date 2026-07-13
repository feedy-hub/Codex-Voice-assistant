$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$payload = [Console]::In.ReadToEnd()
$scriptPath = Join-Path (Split-Path $PSScriptRoot -Parent) "scripts\hook.py"
$payloadPath = Join-Path ([IO.Path]::GetTempPath()) ("codex-voice-brief-hook-" + [Guid]::NewGuid().ToString("N") + ".json")

try {
    [IO.File]::WriteAllText($payloadPath, $payload, [Text.UTF8Encoding]::new($false))
    $py = Get-Command py -ErrorAction SilentlyContinue
    if ($py) {
        & $py.Source -3 $scriptPath --payload-file $payloadPath
        exit $LASTEXITCODE
    }

    $python = Get-Command python -ErrorAction SilentlyContinue
    if ($python) {
        & $python.Source $scriptPath --payload-file $payloadPath
        exit $LASTEXITCODE
    }

    [Console]::Out.Write('{}')
    exit 0
}
catch {
    [Console]::Error.WriteLine("Codex Voice Brief Avatar launcher error: $($_.Exception.Message)")
    [Console]::Out.Write('{}')
    exit 0
}
finally {
    Remove-Item -LiteralPath $payloadPath -Force -ErrorAction SilentlyContinue
}
