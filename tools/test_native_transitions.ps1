# PowerShell helper to test native chapter/episode transitions with unified disc data.
# Run with PowerShell (or double click tools/test_native_transitions.cmd).

param(
    [switch]$Windowed,
    [switch]$UseLocaleEmulator,
    [switch]$DirectDrawCompat
)

$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
if (-not $scriptDir) { $scriptDir = $PSScriptRoot }
$repoDir = Split-Path -Parent $scriptDir
if (-not (Test-Path -LiteralPath (Join-Path $repoDir 'patch\DDrawCompat\ddraw.dll') -PathType Leaf)) {
    $fallbackRepo = "c:\Users\mique\Documents\Antigravity\warofgenesis3englishpatch"
    if (Test-Path -LiteralPath (Join-Path $fallbackRepo 'patch\DDrawCompat\ddraw.dll') -PathType Leaf) {
        $repoDir = $fallbackRepo
    }
}
$stagedData = "C:\Temp\Genesis3-unified-disc\data"
$sandboxGame = "E:\Games\Genesis3part1_NativeTest"

$exeName = if ($Windowed) { "G3Launch_Windowed.exe" } else { "G3Launch.exe" }
$exePath = Join-Path $sandboxGame $exeName

# This is a temporary DirectDraw compatibility wrapper; never replace an
# existing ddraw.dll or silently bundle its binary in the code-only ZIP.
$ddrawSource = Join-Path $repoDir 'patch\DDrawCompat\ddraw.dll'
$ddrawIniSource = Join-Path $repoDir 'patch\DDrawCompat\DDrawCompat.ini'
$ddrawTarget = Join-Path $sandboxGame 'ddraw.dll'
$ddrawIniTarget = Join-Path $sandboxGame 'DDrawCompat.ini'
$ddrawCopied = $false
$ddrawIniCopied = $false

# The native 1.04a engine needs 16-bit DirectDraw compatibility on Windows 11.
# This HKCU AppCompatFlags value is specific to the executable path.
$compatKey = 'HKCU:\Software\Microsoft\Windows NT\CurrentVersion\AppCompatFlags\Layers'
$compatPrevious = $null
$compatHadValue = $false
$compatChanged = $false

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
    if ($DirectDrawCompat) {
        $arguments += '-DirectDrawCompat'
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
    if ($DirectDrawCompat) {
        if (-not (Test-Path -LiteralPath $ddrawSource -PathType Leaf) -or
            -not (Test-Path -LiteralPath $ddrawIniSource -PathType Leaf)) {
            throw 'DDrawCompat files missing. Run from a repository checkout containing patch/DDrawCompat. No game files were changed.'
        }
        if ((Test-Path -LiteralPath $ddrawTarget) -or
            (Test-Path -LiteralPath $ddrawIniTarget)) {
            throw 'A ddraw.dll or DDrawCompat.ini already exists in the sandbox. Refusing to overwrite it; inspect or back it up manually.'
        }
        Copy-Item -LiteralPath $ddrawSource -Destination $ddrawTarget -ErrorAction Stop
        $ddrawCopied = $true
        Copy-Item -LiteralPath $ddrawIniSource -Destination $ddrawIniTarget -ErrorAction Stop
        $ddrawIniCopied = $true
        Write-Host 'Temporary DDrawCompat wrapper installed in sandbox.' -ForegroundColor Cyan
    }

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
    Write-Host " - Test 2: Load a SAFE existing boundary save (the prior accepted test used Slot 1, G30000.sav)." 
    Write-Host "   Do not overwrite a save; observe if the scenario changes without disc prompts."

    # The wrapper is not enough on every driver: set the same compatibility
    # mitigation used by successful earlier Windows 11 research tests.
    if (-not (Test-Path -LiteralPath $compatKey)) {
        New-Item -Path $compatKey -Force -ErrorAction Stop | Out-Null
    }
    $oldLayer = (Get-ItemProperty -LiteralPath $compatKey -ErrorAction Stop).PSObject.Properties[$exePath]
    if ($null -ne $oldLayer) {
        $compatHadValue = $true
        $compatPrevious = [string]$oldLayer.Value
    }
    if ($compatHadValue -and $compatPrevious -match '(?i)(?:^|\s)DWM8And16BitMitigation(?:\s|$)') {
        Write-Host 'Existing 16-bit DirectDraw compatibility flag detected.' -ForegroundColor Cyan
    } else {
        $newLayer = if ($compatHadValue -and $compatPrevious.Trim()) {
            $compatPrevious.Trim() + ' DWM8And16BitMitigation'
        } else {
            '~ DWM8And16BitMitigation'
        }
        New-ItemProperty -LiteralPath $compatKey -Name $exePath -PropertyType String -Value $newLayer -Force -ErrorAction Stop | Out-Null
        $compatChanged = $true
        Write-Host 'Temporarily enabled DWM8And16BitMitigation for game executable.' -ForegroundColor Cyan
    }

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
catch {
    Write-Host "`n[ERROR AL BANC DE PROVES] $($_.Exception.Message)" -ForegroundColor Red
}
finally {
    Write-Host "`nCleaning up temporary environment..." -ForegroundColor Yellow
    if ($compatChanged) {
        try {
            if ($compatHadValue) {
                Set-ItemProperty -LiteralPath $compatKey -Name $exePath -Value $compatPrevious -ErrorAction Stop
            } else {
                Remove-ItemProperty -LiteralPath $compatKey -Name $exePath -ErrorAction Stop
            }
            Write-Host 'Restored previous per-executable DirectDraw compatibility setting.' -ForegroundColor Cyan
        } catch {
            Write-Warning "Could not restore compatibility layer for $exePath : $($_.Exception.Message)"
        }
    }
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
    if ($ddrawIniCopied) {
        Remove-Item -LiteralPath $ddrawIniTarget -Force -ErrorAction SilentlyContinue
    }
    if ($ddrawCopied) {
        Remove-Item -LiteralPath $ddrawTarget -Force -ErrorAction SilentlyContinue
    }
    if ($ddrawCopied -or $ddrawIniCopied) {
        Write-Host 'Removed temporary DDrawCompat files from sandbox.' -ForegroundColor Cyan
    }
    Write-Host "Cleanup completed successfully." -ForegroundColor Green
    Write-Host "`nPrem Enter per tancar aquesta finestra..."
    $null = Read-Host
}
