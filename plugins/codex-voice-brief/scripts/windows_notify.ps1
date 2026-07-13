param([int]$DurationSeconds = 4)

$ErrorActionPreference = "Stop"
$payload = [Console]::In.ReadToEnd().Replace("`r", "")
$parts = $payload.Split("`n", 2)
$title = if ($parts.Length -gt 0 -and $parts[0]) { $parts[0] } else { "Codex Voice Brief" }
$body = if ($parts.Length -gt 1) { $parts[1] } else { "任务已结束。" }

Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$notify = New-Object System.Windows.Forms.NotifyIcon
try {
    $notify.Icon = [System.Drawing.SystemIcons]::Information
    $notify.Visible = $true
    $notify.BalloonTipTitle = $title
    $notify.BalloonTipText = $body
    $notify.BalloonTipIcon = [System.Windows.Forms.ToolTipIcon]::Info
    $notify.ShowBalloonTip([Math]::Max(1000, [Math]::Min(15000, $DurationSeconds * 1000)))
    Start-Sleep -Seconds ([Math]::Max(1, [Math]::Min(15, $DurationSeconds)))
    exit 0
}
catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 1
}
finally {
    $notify.Visible = $false
    $notify.Dispose()
}
