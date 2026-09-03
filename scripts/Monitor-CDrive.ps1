[CmdletBinding()]
param(
    [ValidateRange(1, 1024)]
    [int]$ThresholdGB = 20,

    [Nullable[long]]$FreeBytesOverride,

    [switch]$NoNotification
)

$ErrorActionPreference = 'Stop'

$freeBytes = if ($PSBoundParameters.ContainsKey('FreeBytesOverride')) {
    [long]$FreeBytesOverride
} else {
    [long](Get-PSDrive -Name C).Free
}
$thresholdBytes = [long]$ThresholdGB * 1GB
$freeGB = [math]::Round($freeBytes / 1GB, 2)

if ($freeBytes -ge $thresholdBytes) {
    $status = 'OK'
    $exitCode = 0
} else {
    $status = 'ALERT'
    $exitCode = 2
}

if (-not $NoNotification) {
    $logDirectory = Join-Path (Split-Path -Parent $PSScriptRoot) 'logs'
    $stateFile = Join-Path $logDirectory 'c-drive-monitor.state'
    $logFile = Join-Path $logDirectory 'c-drive-monitor.log'
    New-Item -ItemType Directory -Path $logDirectory -Force | Out-Null

    $previousStatus = if (Test-Path -LiteralPath $stateFile) {
        (Get-Content -LiteralPath $stateFile -Raw -Encoding UTF8).Trim()
    } else {
        ''
    }
    "$((Get-Date).ToString('s')) $status C_FREE_GB=$freeGB THRESHOLD_GB=$ThresholdGB" |
        Add-Content -LiteralPath $logFile -Encoding UTF8

    if ($status -eq 'ALERT' -and $previousStatus -ne 'ALERT') {
        & msg.exe * "C盘空间不足：剩余 $freeGB GB，阈值为 $ThresholdGB GB。请检查 Docker、WSL 转储或临时文件。" 2>$null
    }
    if ($status -eq 'OK' -and $previousStatus -eq 'ALERT') {
        & msg.exe * "C盘空间已恢复：当前剩余 $freeGB GB。" 2>$null
    }
    Set-Content -LiteralPath $stateFile -Value $status -Encoding UTF8 -NoNewline
}

Write-Output "$status C_FREE_GB=$freeGB THRESHOLD_GB=$ThresholdGB"
exit $exitCode
