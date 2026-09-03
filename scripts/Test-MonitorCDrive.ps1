$ErrorActionPreference = 'Stop'

$monitor = Join-Path $PSScriptRoot 'Monitor-CDrive.ps1'
if (-not (Test-Path -LiteralPath $monitor)) {
    throw "Monitor script is missing: $monitor"
}

function Assert-Equal {
    param(
        [Parameter(Mandatory)]$Actual,
        [Parameter(Mandatory)]$Expected,
        [Parameter(Mandatory)][string]$Message
    )

    if ($Actual -ne $Expected) {
        throw "$Message. Expected '$Expected', got '$Actual'."
    }
}

$normalBytes = 25GB
$normal = & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $monitor -ThresholdGB 20 -FreeBytesOverride $normalBytes -NoNotification
Assert-Equal -Actual $LASTEXITCODE -Expected 0 -Message 'Normal-space probe exit code'
if ($normal -notmatch '^OK C_FREE_GB=25') {
    throw "Normal-space probe output was unexpected: $normal"
}

$lowBytes = 19GB
$low = & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $monitor -ThresholdGB 20 -FreeBytesOverride $lowBytes -NoNotification
Assert-Equal -Actual $LASTEXITCODE -Expected 2 -Message 'Low-space probe exit code'
if ($low -notmatch '^ALERT C_FREE_GB=19') {
    throw "Low-space probe output was unexpected: $low"
}

Write-Output 'PASS: C drive monitor normal and low-space probes behave as expected.'
