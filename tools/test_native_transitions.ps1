# PowerShell helper to test native chapter/episode transitions with unified disc data.
# Run with PowerShell (or right click -> Run with PowerShell).

$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$repoDir = Split-Path -Parent $scriptDir
$stagedData = "C:\Temp\Genesis3-unified-disc\data"
$sandboxGame = "E:\Games\Genesis3part1_NativeTest"
$exePath = Join-Path $sandboxGame "G3Launch.exe"

if (-not (Test-Path $stagedData)) {
    Write-Error "Staged disc data directory not found: $stagedData"
    exit 1
}

if (-not (Test-Path $exePath)) {
    Write-Error "Test game launcher not found: $exePath"
    exit 1
}

# Ensure running elevated so subst drive and HKLM are synchronized
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = [Security.Principal.WindowsPrincipal]$identity
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Host "Elevating helper to Administrator..." -ForegroundColor Cyan
    Start-Process powershell -Verb RunAs -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`""
    exit 0
}

Write-Host "=== Genesis III Native Patch Transition Test ===" -ForegroundColor Green
Write-Host "1. Mounting F:\ virtual drive to $stagedData..."

# Backup current registry CDRoot
$regPath = "HKLM:\Software\WOW6432Node\Softmax\창세기전3"
$originalCdRoot = $null
if (Test-Path $regPath) {
    $item = Get-ItemProperty -Path $regPath -Name "CDRoot" -ErrorAction SilentlyContinue
    if ($item) {
        $originalCdRoot = $item.CDRoot
    }
}

try {
    # Mount F:\ to staged data
    & "$env:SystemRoot\System32\subst.exe" F: $stagedData
    Write-Host "   F:\ successfully mapped." -ForegroundColor Cyan

    # Point registry to F:\
    $cdRootBytes = [Text.Encoding]::ASCII.GetBytes("F:\`0")
    Set-ItemProperty -Path $regPath -Name "CDRoot" -Value $cdRootBytes -Type Binary
    Write-Host "2. Registry CDRoot updated to F:\" -ForegroundColor Cyan

    Write-Host "`nReady for testing:" -ForegroundColor Yellow
    Write-Host " - Test 1: Select 'New Game' -> Select 'Episode 2' or 'Episode 3'."
    Write-Host "   Observe if it begins cutscenes directly without requesting Disc 2 or Disc 3."
    Write-Host " - Test 2: Select 'Load Game' -> Load Slot 10 (G30009.sav)."
    Write-Host "   Observe if scenario progresses without disc prompts."
    Write-Host "`nLaunching game in sandbox..." -ForegroundColor Green

    $process = Start-Process -FilePath $exePath -WorkingDirectory $sandboxGame -PassThru
    $process.WaitForExit()
    Write-Host "`nGame exited with code $($process.ExitCode)." -ForegroundColor Cyan
}
finally {
    Write-Host "`nCleaning up temporary environment..." -ForegroundColor Yellow
    & "$env:SystemRoot\System32\subst.exe" F: /d 2>$null
    if ($originalCdRoot) {
        Set-ItemProperty -Path $regPath -Name "CDRoot" -Value $originalCdRoot -Type Binary
        Write-Host "Restored original registry CDRoot." -ForegroundColor Cyan
    }
    Write-Host "Cleanup completed successfully." -ForegroundColor Green
}
