param(
    [int]$Rate = 1,
    [int]$Volume = 100,
    [string]$VoiceContains = "",
    [string]$TextFile = ""
)

$ErrorActionPreference = "Stop"
if (-not [string]::IsNullOrWhiteSpace($TextFile)) {
    $text = [IO.File]::ReadAllText($TextFile, [Text.Encoding]::UTF8).Trim()
} else {
    $text = [Console]::In.ReadToEnd().Trim()
}
if ([string]::IsNullOrWhiteSpace($text)) { exit 0 }

Add-Type -AssemblyName System.Speech
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
$synth.Rate = [Math]::Max(-10, [Math]::Min(10, $Rate))
$synth.Volume = [Math]::Max(0, [Math]::Min(100, $Volume))

try {
    $voices = @($synth.GetInstalledVoices() | Where-Object { $_.Enabled })
    $selected = $null
    if (-not [string]::IsNullOrWhiteSpace($VoiceContains)) {
        $selected = $voices | Where-Object {
            $_.VoiceInfo.Name -like "*$VoiceContains*" -or $_.VoiceInfo.Description -like "*$VoiceContains*"
        } | Select-Object -First 1
    }
    if (-not $selected) {
        $selected = $voices | Where-Object {
            $_.VoiceInfo.Culture.Name -like "zh-*"
        } | Select-Object -First 1
    }
    if ($selected) { $synth.SelectVoice($selected.VoiceInfo.Name) }
    $synth.Speak($text)
    exit 0
}
catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 1
}
finally {
    $synth.Dispose()
}
