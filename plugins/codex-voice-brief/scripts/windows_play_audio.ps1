param(
    [Parameter(Mandatory = $true)]
    [string]$MediaFile,
    [int]$Volume = 100
)

$ErrorActionPreference = "Stop"
if (-not (Test-Path -LiteralPath $MediaFile)) { exit 2 }

Add-Type -AssemblyName PresentationCore
$player = New-Object System.Windows.Media.MediaPlayer
$script:ended = $false
$script:failed = $false
$player.add_MediaEnded({ $script:ended = $true })
$player.add_MediaFailed({ $script:failed = $true })
$player.Volume = [Math]::Max(0.0, [Math]::Min(1.0, $Volume / 100.0))

try {
    $player.Open([Uri](Resolve-Path -LiteralPath $MediaFile).Path)
    $openDeadline = (Get-Date).AddSeconds(15)
    while (-not $player.NaturalDuration.HasTimeSpan -and -not $script:failed -and (Get-Date) -lt $openDeadline) {
        Start-Sleep -Milliseconds 50
    }
    if ($script:failed -or -not $player.NaturalDuration.HasTimeSpan) { exit 3 }

    $duration = $player.NaturalDuration.TimeSpan.TotalSeconds
    $player.Play()
    $playDeadline = (Get-Date).AddSeconds([Math]::Max(5, $duration + 5))
    while (-not $script:ended -and -not $script:failed -and (Get-Date) -lt $playDeadline) {
        Start-Sleep -Milliseconds 50
    }
    if ($script:failed) { exit 4 }
    exit 0
}
finally {
    $player.Close()
}
