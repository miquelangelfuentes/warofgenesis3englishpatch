# PowerShell helper to test native chapter/episode transitions with unified disc data.
# Run with PowerShell (or double click tools/test_native_transitions.cmd).

param(
    [switch]$Windowed,
    [switch]$UseLocaleEmulator,
    [switch]$DirectDrawCompat,
    [string]$GameDirectory,
    [string]$StagedData,
    [string]$LocaleEmulator,
    [string]$LocaleProfile,
    [string]$ConfigPath
)

$ErrorActionPreference = "Stop"

$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = [Security.Principal.WindowsPrincipal]$identity
$isElevated = $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

function Fail-Preflight {
    param([string]$Message)
    Write-Host "[ERROR] $Message" -ForegroundColor Red
    if ($isElevated) {
        Write-Host "`nPrem Enter per tancar aquesta finestra..."
        $null = Read-Host
    }
    exit 1
}

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
if (-not $scriptDir) { $scriptDir = $PSScriptRoot }
$repoDir = Split-Path -Parent $scriptDir

# Optional local JSON config (copy patch/config.example.json to patch/config.local.json)
$effectiveConfigPath = if ($ConfigPath) { $ConfigPath } else { Join-Path $repoDir 'patch\config.local.json' }
$config = $null
if ($ConfigPath -and -not (Test-Path -LiteralPath $ConfigPath -PathType Leaf)) {
    Fail-Preflight "Config file not found: $ConfigPath"
}
if (Test-Path -LiteralPath $effectiveConfigPath -PathType Leaf) {
    $config = Get-Content -LiteralPath $effectiveConfigPath -Raw | ConvertFrom-Json
}

$sandboxGame = if ($GameDirectory) {
    $GameDirectory
} elseif ($config -and $config.nativeGameDirectory) {
    [string]$config.nativeGameDirectory
} elseif ($config -and $config.gameDirectory) {
    [string]$config.gameDirectory
} else {
    $null
}

if (-not $sandboxGame) {
    Fail-Preflight "Game directory not configured. Pass -GameDirectory or set 'nativeGameDirectory'/'gameDirectory' in patch/config.local.json (copy from patch/config.example.json)."
}

$resolvedStagedData = if ($StagedData) {
    $StagedData
} elseif ($config -and $config.stagedData) {
    [string]$config.stagedData
} else {
    $candidateStage = Join-Path $sandboxGame 'G3Part1LocalCD'
    if (Test-Path -LiteralPath $candidateStage -PathType Container) {
        $candidateStage
    } else {
        $null
    }
}

if (-not $resolvedStagedData) {
    Fail-Preflight "Staged disc data directory not configured. Pass -StagedData, set 'stagedData' in patch/config.local.json (copy from patch/config.example.json), or place merged discs in $sandboxGame\G3Part1LocalCD."
}

$lePath = if ($LocaleEmulator) {
    $LocaleEmulator
} elseif ($config -and $config.localeEmulator) {
    [string]$config.localeEmulator
} else {
    $null
}

$leProfile = if ($LocaleProfile) {
    $LocaleProfile
} elseif ($config -and $config.localeProfile) {
    [string]$config.localeProfile
} else {
    $null
}

$baseExePath = Join-Path $sandboxGame 'G3Launch.exe'
$exeName = if ($Windowed) { "G3Launch_Windowed.exe" } else { "G3Launch.exe" }
$exePath = Join-Path $sandboxGame $exeName
$windowedExeCreated = $false

# This is a temporary DirectDraw compatibility wrapper; never replace an
# existing ddraw.dll or silently bundle its binary in the code-only ZIP.
$ddrawSource = Join-Path $repoDir 'patch\DDrawCompat\ddraw.dll'
$ddrawIniSource = Join-Path $repoDir 'patch\DDrawCompat\DDrawCompat.ini'
$ddrawTarget = Join-Path $sandboxGame 'ddraw.dll'
$ddrawIniTarget = Join-Path $sandboxGame 'DDrawCompat.ini'
$ddrawCopied = $false
$ddrawIniCopied = $false

# The native 1.04a engine needs 16-bit DirectDraw compatibility on modern Windows.
# This HKCU AppCompatFlags value is specific to the executable path.
$compatKey = 'HKCU:\Software\Microsoft\Windows NT\CurrentVersion\AppCompatFlags\Layers'
$compatPrevious = $null
$compatHadValue = $false
$compatChanged = $false

if (-not (Test-Path -LiteralPath $resolvedStagedData -PathType Container)) {
    Fail-Preflight "Staged disc data directory not found: $resolvedStagedData"
}

if ($Windowed) {
    if (-not (Test-Path -LiteralPath $exePath -PathType Leaf) -and
        -not (Test-Path -LiteralPath $baseExePath -PathType Leaf)) {
        Fail-Preflight "Game launcher not found: $baseExePath (or $exePath)"
    }
} elseif (-not (Test-Path -LiteralPath $exePath -PathType Leaf)) {
    Fail-Preflight "Test game launcher not found: $exePath"
}

if ($UseLocaleEmulator) {
    if (-not $lePath -or -not (Test-Path -LiteralPath $lePath -PathType Leaf)) {
        Fail-Preflight "Locale Emulator executable not found. Pass -LocaleEmulator or set 'localeEmulator' in patch/config.local.json (copy from patch/config.example.json)."
    }
    if (-not $leProfile -or $leProfile -match 'REPLACE-WITH') {
        Fail-Preflight "Valid Locale Emulator Korean profile GUID not configured. Pass -LocaleProfile or set 'localeProfile' in patch/config.local.json."
    }
}

# Ensure running elevated so subst drive and HKLM are synchronized
if (-not $isElevated) {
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
    if ($GameDirectory) {
        $arguments += @('-GameDirectory', ('"' + $GameDirectory + '"'))
    }
    if ($StagedData) {
        $arguments += @('-StagedData', ('"' + $StagedData + '"'))
    }
    if ($LocaleEmulator) {
        $arguments += @('-LocaleEmulator', ('"' + $LocaleEmulator + '"'))
    }
    if ($LocaleProfile) {
        $arguments += @('-LocaleProfile', ('"' + $LocaleProfile + '"'))
    }
    if ($ConfigPath) {
        $arguments += @('-ConfigPath', ('"' + $ConfigPath + '"'))
    }
    $elevated = Start-Process -FilePath 'powershell.exe' -Verb RunAs -ArgumentList $arguments -Wait -PassThru
    exit $elevated.ExitCode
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
    Fail-Preflight "No unused drive letter available for temporary CD mounting."
}

$virtualDrive = "${selectedLetter}:"
$virtualDriveRoot = "${selectedLetter}:\"
Write-Host "1. Selected unused drive letter: $virtualDrive (verified free)" -ForegroundColor Cyan
Write-Host "   Mounting $virtualDrive to $resolvedStagedData..."

# Configure both the Korean Unicode key and the CP1252 mojibake alias so that
# alpha.dll finds CDRoot under both Locale Emulator (CP949) and native Windows (CP1252)
$regKeys = @(
    "HKLM:\Software\WOW6432Node\Softmax\창세기전3",
    "HKLM:\Software\WOW6432Node\Softmax\Ã¢¼¼±âÀü3"
)

$originalCdRoots = @{}
$originalAllowWindowModes = @{}
$allowWindowModeChanged = $false
foreach ($k in $regKeys) {
    if (Test-Path $k) {
        $item = Get-ItemProperty -Path $k -Name "CDRoot" -ErrorAction SilentlyContinue
        if ($item) {
            $originalCdRoots[$k] = $item.CDRoot
        }
        $winItem = Get-ItemProperty -Path $k -Name "AllowWindowMode" -ErrorAction SilentlyContinue
        if ($winItem) {
            $originalAllowWindowModes[$k] = $winItem.AllowWindowMode
        }
    }
}

function Initialize-WindowedExecutable {
    param(
        [string]$SourcePath,
        [string]$DestinationPath
    )
    $source = [IO.File]::ReadAllBytes($SourcePath)
    $needle = [Text.Encoding]::ASCII.GetBytes('/startjob:6 /startfile:0 /full')
    $replacement = [Text.Encoding]::ASCII.GetBytes('/startjob:6 /startfile:0      ')
    $match = -1

    for ($index = 0; $index -le $source.Length - $needle.Length; $index++) {
        $equal = $true
        for ($byte = 0; $byte -lt $needle.Length; $byte++) {
            if ($source[$index + $byte] -ne $needle[$byte]) {
                $equal = $false
                break
            }
        }
        if ($equal) {
            if ($match -ge 0) {
                throw 'The fullscreen command occurred more than once in G3Launch.exe.'
            }
            $match = $index
        }
    }

    if ($match -lt 0) {
        throw 'The fullscreen command was not found in G3Launch.exe.'
    }
    [Array]::Copy($replacement, 0, $source, $match, $replacement.Length)
    [IO.File]::WriteAllBytes($DestinationPath, $source)
}

try {
    if ($Windowed -and -not (Test-Path -LiteralPath $exePath -PathType Leaf)) {
        Initialize-WindowedExecutable -SourcePath $baseExePath -DestinationPath $exePath
        $windowedExeCreated = $true
        Write-Host 'Created temporary G3Launch_Windowed.exe from G3Launch.exe.' -ForegroundColor Cyan
    }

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
    & "$env:SystemRoot\System32\subst.exe" $virtualDrive $resolvedStagedData
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path (Join-Path $virtualDriveRoot "G3CD_0"))) {
        throw "Failed to mount $virtualDrive to $resolvedStagedData or verify G3CD_0 marker."
    }
    Write-Host "   $virtualDrive successfully mapped to staged data." -ForegroundColor Cyan

    # Point registry to the active virtual drive root across both locale key variants
    $cdRootBytes = [Text.Encoding]::ASCII.GetBytes("${virtualDriveRoot}`0")
    foreach ($k in $regKeys) {
        if (-not (Test-Path $k)) {
            New-Item -Path $k -Force | Out-Null
        }
        Set-ItemProperty -Path $k -Name "CDRoot" -Value $cdRootBytes -Type Binary
        if ($Windowed) {
            Set-ItemProperty -Path $k -Name "AllowWindowMode" -Value ([byte[]](1, 0, 0, 0)) -Type Binary
            $allowWindowModeChanged = $true
        }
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

    if ($UseLocaleEmulator) {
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
        if ($allowWindowModeChanged -and (Test-Path $k)) {
            if ($originalAllowWindowModes.ContainsKey($k)) {
                Set-ItemProperty -Path $k -Name "AllowWindowMode" -Value $originalAllowWindowModes[$k] -Type Binary
            } else {
                Remove-ItemProperty -Path $k -Name "AllowWindowMode" -ErrorAction SilentlyContinue
            }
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
    if ($windowedExeCreated -and (Test-Path -LiteralPath $exePath -PathType Leaf)) {
        Remove-Item -LiteralPath $exePath -Force -ErrorAction SilentlyContinue
        Write-Host 'Removed temporary G3Launch_Windowed.exe.' -ForegroundColor Cyan
    }
    Write-Host "Cleanup completed successfully." -ForegroundColor Green
    Write-Host "`nPrem Enter per tancar aquesta finestra..."
    $null = Read-Host
}
