# PowerShell helper to test native chapter/episode transitions with unified disc data.
# Run with PowerShell (or double click tools/test_native_transitions.cmd).

param(
    [switch]$Windowed,
    [switch]$UseLocaleEmulator
)

$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
if (-not $scriptDir) { $scriptDir = $PSScriptRoot }
$repoDir = Split-Path -Parent $scriptDir
$stagedData = "C:\Temp\Genesis3-unified-disc\data"
$sandboxGame = "E:\Games\Genesis3part1_NativeTest"

$exeName = if ($Windowed) { "G3Launch_Windowed.exe" } else { "G3Launch.exe" }
$exePath = Join-Path $sandboxGame $exeName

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
    $arguments = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ('"' + $PSCommandPath + '"'))
    if ($Windowed) {
        $arguments += '-Windowed'
    }
    if ($UseLocaleEmulator) {
        $arguments += '-UseLocaleEmulator'
    }
    Start-Process -FilePath 'powershell.exe' -Verb RunAs -ArgumentList $arguments
    exit 0
}

Write-Host "=== Genesis III Native Patch Transition Test ===" -ForegroundColor Green

# 1. Safely detect an unused drive letter (never overwrite an active drive)
$preferredLetters = @('F', 'V', 'W', 'X', 'Y', 'Z')
$selectedLetter = $null

foreach ($letter in $preferredLetters) {
    if (-not (Test-Path "${letter}:\" -ErrorAction SilentlyContinue)) {
        $selectedLetter = $letter
        break
    }
}

if (-not $selectedLetter) {
    # Scan remaining alphabet if preferred letters are taken
    foreach ($code in 68..90) { # 'D' through 'Z'
        $candidate = [char]$code
        if (-not (Test-Path "${candidate}:\" -ErrorAction SilentlyContinue)) {
            $selectedLetter = [string]$candidate
            break
        }
    }
}

if (-not $selectedLetter) {
    Write-Error "No unused drive letter available for temporary CD mounting."
    exit 1
}

$virtualDrive = "${selectedLetter}:"
$virtualDriveRoot = "${selectedLetter}:\"
Write-Host "1. Selected unused drive letter: $virtualDrive (verified free)" -ForegroundColor Cyan
Write-Host "   Mounting $virtualDrive to $stagedData..."

# Configure both the Korean Unicode key and the CP1252 mojibake alias so that
# alpha.dll finds CDRoot under both Locale Emulator (CP949) and native Windows 11 (CP1252)
$regKeys = @(
    "HKLM:\Software\WOW6432Node\Softmax\창세기전3",
    "HKLM:\Software\WOW6432Node\Softmax\Ã¢¼¼±âÀü3"
)

$originalCdRoots = @{}
foreach ($k in $regKeys) {
    if (Test-Path $k) {
        $item = Get-ItemProperty -Path $k -Name "CDRoot" -ErrorAction SilentlyContinue
        if ($item) {
            $originalCdRoots[$k] = $item.CDRoot
        }
    }
}

try {
    # Mount virtual drive to staged data
    & "$env:SystemRoot\System32\subst.exe" $virtualDrive $stagedData
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path (Join-Path $virtualDriveRoot "G3CD_0"))) {
        throw "Failed to mount $virtualDrive to $stagedData or verify G3CD_0 marker."
    }
    Write-Host "   $virtualDrive successfully mapped to staged data." -ForegroundColor Cyan

    # Point registry to the active virtual drive root across both locale key variants
    $cdRootBytes = [Text.Encoding]::ASCII.GetBytes("${virtualDriveRoot}`0")
    foreach ($k in $regKeys) {
        if (-not (Test-Path $k)) {
            New-Item -Path $k -Force | Out-Null
        }
        Set-ItemProperty -Path $k -Name "CDRoot" -Value $cdRootBytes -Type Binary
    }
    Write-Host "2. Registry CDRoot updated to $virtualDriveRoot (Unicode & CP1252 alias)" -ForegroundColor Cyan

    Write-Host "`nReady for testing:" -ForegroundColor Yellow
    Write-Host " - Test 1: Select 'New Game' -> Select 'Episode 2' or 'Episode 3'."
    Write-Host "   Observe if it begins cutscenes directly without requesting Disc 2 or Disc 3."
    Write-Host " - Test 2: Select 'Load Game' -> Load Slot 10 (G30009.sav)."
    Write-Host "   Observe if scenario progresses without disc prompts."

    $lePath = "C:\Users\mique\Downloads\Locale.Emulator.2.5.0.1\LEProc.exe"
    $leProfile = "2285a794-f065-4b7e-a086-20245d7843e1"
    
    if ($UseLocaleEmulator -and (Test-Path $lePath)) {
        Write-Host "`nLaunching game ($exeName) with Locale Emulator..." -ForegroundColor Green
        $process = Start-Process -FilePath $lePath -ArgumentList @("-runas", $leProfile, "`"$exePath`"") -WorkingDirectory $sandboxGame -PassThru
    } else {
        Write-Host "`nLaunching game ($exeName) in sandbox..." -ForegroundColor Green
        $process = Start-Process -FilePath $exePath -WorkingDirectory $sandboxGame -PassThru
    }
    
    $process.WaitForExit()
    Write-Host "`nGame exited with code $($process.ExitCode)." -ForegroundColor Cyan
}
finally {
    Write-Host "`nCleaning up temporary environment..." -ForegroundColor Yellow
    if ($virtualDrive) {
        & "$env:SystemRoot\System32\subst.exe" $virtualDrive /d 2>$null
        Write-Host "Unmounted temporary drive $virtualDrive." -ForegroundColor Cyan
    }
    foreach ($k in $regKeys) {
        if ($originalCdRoots.ContainsKey($k)) {
            Set-ItemProperty -Path $k -Name "CDRoot" -Value $originalCdRoots[$k] -Type Binary
            Write-Host "Restored original registry CDRoot for $k." -ForegroundColor Cyan
        }
    }
    Write-Host "Cleanup completed successfully." -ForegroundColor Green
    Write-Host "`nPrem Enter per tancar aquesta finestra..."
    $null = Read-Host
}
