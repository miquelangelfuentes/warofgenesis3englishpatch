param(
    [switch]$Windowed,
    [switch]$MountedDiscAudio,
    [switch]$DirectDrawCompat
)

$ErrorActionPreference = 'Stop'

$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = [Security.Principal.WindowsPrincipal]::new($identity)
$isAdmin = $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

if (-not $isAdmin) {
    $arguments = @(
        '-NoProfile',
        '-ExecutionPolicy', 'Bypass',
        '-WindowStyle', 'Hidden',
        '-File', ('"' + $PSCommandPath + '"')
    )
    if ($Windowed) {
        $arguments += '-Windowed'
    }
    if ($MountedDiscAudio) {
        $arguments += '-MountedDiscAudio'
    }
    if ($DirectDrawCompat) {
        $arguments += '-DirectDrawCompat'
    }
    Start-Process -FilePath 'powershell.exe' -Verb RunAs -ArgumentList $arguments
    exit
}

$configPath = Join-Path $PSScriptRoot 'config.local.json'
if (-not (Test-Path -LiteralPath $configPath -PathType Leaf)) {
    throw 'Copy config.example.json to config.local.json and configure your local paths first.'
}
$config = Get-Content -LiteralPath $configPath -Raw | ConvertFrom-Json
foreach ($field in @('gameDirectory', 'localeEmulator', 'localeProfile', 'python')) {
    if (-not $config.$field) { throw "Missing configuration field: $field" }
}
$gameDirectory = $config.gameDirectory
$gameExecutable = Join-Path $gameDirectory 'G3Launch.exe'
$windowedExecutable = Join-Path $gameDirectory 'G3Launch_Windowed.exe'
$localeEmulator = $config.localeEmulator
$localeProfile = $config.localeProfile
$python = $config.python
$monitor = Join-Path $PSScriptRoot 'runtime_name_monitor.py'
$discDirectories = @(
    (Join-Path $gameDirectory 'G3Part1Disk0'),
    (Join-Path $gameDirectory 'G3Part1Disk1'),
    (Join-Path $gameDirectory 'G3Part1Disk2'),
    (Join-Path $gameDirectory 'G3Part1Disk3')
)
$localCdDirectory = Join-Path $gameDirectory 'G3Part1LocalCD'
$localCdReadyFile = Join-Path $localCdDirectory '.genesis3_local_cd_ready'
$localCdVersion = 'Genesis III local CD view version 4'
$ddrawCompatSource = Join-Path $PSScriptRoot 'DDrawCompat\ddraw.dll'
$ddrawCompatConfigSource = Join-Path $PSScriptRoot 'DDrawCompat\DDrawCompat.ini'
$ddrawCompatTarget = Join-Path $gameDirectory 'ddraw.dll'
$ddrawCompatConfigTarget = Join-Path $gameDirectory 'DDrawCompat.ini'
$alpha104Sha256 = 'B7201EF409552F144E8362D90808FE5C061ABAA4A4BBE439BF9ED72A4A28D4A8'

function Show-LauncherMessage {
    param([string]$Message)

    Add-Type -AssemblyName PresentationFramework
    [System.Windows.MessageBox]::Show(
        $Message,
        'Genesis III English Translation Test'
    ) | Out-Null
}

function Initialize-LocalCd {
    if (Test-Path -LiteralPath $localCdReadyFile -PathType Leaf) {
        if ([IO.File]::ReadAllText($localCdReadyFile) -eq $localCdVersion) {
            return
        }
    }

    [IO.Directory]::CreateDirectory($localCdDirectory) | Out-Null
    foreach ($marker in @('G3CD_1', 'G3CD_2', 'G3CD_3')) {
        $staleMarker = Join-Path $localCdDirectory $marker
        if (Test-Path -LiteralPath $staleMarker -PathType Leaf) {
            Remove-Item -LiteralPath $staleMarker -Force
        }
    }

    foreach ($discDirectory in $discDirectories) {
        $sourceRoot = $discDirectory.TrimEnd('\')
        foreach ($sourceFile in Get-ChildItem -LiteralPath $sourceRoot -File -Recurse) {
            $relativePath = $sourceFile.FullName.Substring($sourceRoot.Length + 1)

            # Start with the Disc 0 identity so the tutorial remains available.
            # Scenario transitions update the logical disc number in memory.
            if ($relativePath -match '^(?i:G3CD_[123])$') {
                continue
            }

            $destination = Join-Path $localCdDirectory $relativePath
            $destinationDirectory = Split-Path -Parent $destination
            [IO.Directory]::CreateDirectory($destinationDirectory) | Out-Null

            if (Test-Path -LiteralPath $destination -PathType Leaf) {
                if ((Get-Item -LiteralPath $destination).Length -ne $sourceFile.Length) {
                    if ($relativePath -ieq 'AUTORUN.INF') {
                        continue
                    }
                    throw "Conflicting local-CD file: $relativePath"
                }
                continue
            }

            New-Item -ItemType HardLink -Path $destination -Target $sourceFile.FullName | Out-Null
        }
    }

    if (-not (Test-Path -LiteralPath (Join-Path $localCdDirectory 'G3CD_0'))) {
        throw 'The local CD view is missing the disc-zero marker.'
    }
    foreach ($marker in @('G3CD_1', 'G3CD_2', 'G3CD_3')) {
        if (Test-Path -LiteralPath (Join-Path $localCdDirectory $marker)) {
            throw "The local CD view contains an unexpected marker: $marker"
        }
    }

    [IO.File]::WriteAllText($localCdReadyFile, $localCdVersion)
}

function Initialize-WindowedExecutable {
    $source = [IO.File]::ReadAllBytes($gameExecutable)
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
    [IO.File]::WriteAllBytes($windowedExecutable, $source)
}

function Open-GameRegistryKey {
    $base = [Microsoft.Win32.RegistryKey]::OpenBaseKey(
        [Microsoft.Win32.RegistryHive]::LocalMachine,
        [Microsoft.Win32.RegistryView]::Registry32
    )
    $softmax = $base.OpenSubKey('SOFTWARE\Softmax')
    if (-not $softmax) {
        $base.Dispose()
        throw 'The Genesis III registry installation was not found.'
    }

    try {
        $gameKeyName = $null
        foreach ($subKeyName in $softmax.GetSubKeyNames()) {
            $candidate = $softmax.OpenSubKey($subKeyName)
            try {
                if ($candidate -and $candidate.GetValueNames() -contains 'CDRoot') {
                    $gameKeyName = $subKeyName
                    break
                }
            }
            finally {
                if ($candidate) {
                    $candidate.Dispose()
                }
            }
        }
    }
    finally {
        $softmax.Dispose()
    }

    if (-not $gameKeyName) {
        $base.Dispose()
        throw 'The Genesis III CDRoot setting was not found.'
    }

    $key = $base.OpenSubKey("SOFTWARE\Softmax\$gameKeyName", $true)
    if (-not $key) {
        $base.Dispose()
        throw 'The Genesis III CDRoot setting could not be opened for writing.'
    }

    return [pscustomobject]@{ Base = $base; Key = $key }
}

$requiredFiles = @($gameExecutable, $localeEmulator, $python, $monitor)
if ($DirectDrawCompat) {
    $requiredFiles += $ddrawCompatSource
    $requiredFiles += $ddrawCompatConfigSource
}
foreach ($requiredFile in $requiredFiles) {
    if (-not (Test-Path -LiteralPath $requiredFile -PathType Leaf)) {
        Show-LauncherMessage "Required file not found:`n$requiredFile"
        exit 3
    }
}
$installedAlphaHash = (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $gameDirectory 'alpha.dll')).Hash
if ($installedAlphaHash -ne $alpha104Sha256) {
    Show-LauncherMessage 'This translation build requires The War of Genesis III Part 1 version 1.04a.'
    exit 3
}
foreach ($discDirectory in $discDirectories) {
    if (-not (Test-Path -LiteralPath $discDirectory -PathType Container)) {
        Show-LauncherMessage "Disc dump folder not found:`n$discDirectory"
        exit 3
    }
}

$existing = @(Get-Process -Name 'G3Launch', 'G3Launch_Windowed' -ErrorAction SilentlyContinue)
$activeGame = @($existing | Where-Object { $_.MainWindowHandle -ne 0 -or $_.MainWindowTitle })
if ($activeGame.Count -gt 0) {
    Show-LauncherMessage 'Close every running Genesis III window before using the English translation launcher.'
    exit 1
}

$staleLaunchers = @($existing | Where-Object { $_.MainWindowHandle -eq 0 -and -not $_.MainWindowTitle })
foreach ($staleLauncher in $staleLaunchers) {
    Stop-Process -Id $staleLauncher.Id -Force -ErrorAction SilentlyContinue
}
if ($staleLaunchers.Count -gt 0) {
    Start-Sleep -Milliseconds 500
}

$virtualDrive = $null
$registry = $null
$registryChanged = $false
$restoreCdRoot = $null
$allowWindowModeChanged = $false
$restoreAllowWindowMode = $null
$targetExecutable = $gameExecutable
$targetProcessName = 'G3Launch'
$ddrawCompatInstalled = $false
$ddrawCompatConfigInstalled = $false
$compatKey = 'HKCU:\Software\Microsoft\Windows NT\CurrentVersion\AppCompatFlags\Layers'
$compatPrevious = $null
$compatHadValue = $false
$compatChanged = $false

try {
    if ($DirectDrawCompat) {
        if (Test-Path -LiteralPath $ddrawCompatTarget -PathType Leaf) {
            throw 'An existing ddraw.dll is already present in the game folder. Remove or rename it before using compatibility mode.'
        }
        if (Test-Path -LiteralPath $ddrawCompatConfigTarget -PathType Leaf) {
            throw 'An existing DDrawCompat.ini is already present in the game folder. Remove or rename it before using compatibility mode.'
        }
        Copy-Item -LiteralPath $ddrawCompatSource -Destination $ddrawCompatTarget
        $ddrawCompatInstalled = $true
        Copy-Item -LiteralPath $ddrawCompatConfigSource -Destination $ddrawCompatConfigTarget
        $ddrawCompatConfigInstalled = $true
    }
    if ($Windowed) {
        Initialize-WindowedExecutable
        $targetExecutable = $windowedExecutable
        $targetProcessName = 'G3Launch_Windowed'
    }
    if ($Windowed -or $DirectDrawCompat) {
        if (-not (Test-Path -LiteralPath $compatKey)) {
            New-Item -Path $compatKey -Force -ErrorAction Stop | Out-Null
        }
        $oldLayer = (Get-ItemProperty -LiteralPath $compatKey -ErrorAction Stop).PSObject.Properties[$targetExecutable]
        if ($null -ne $oldLayer) {
            $compatHadValue = $true
            $compatPrevious = [string]$oldLayer.Value
        }
        if (-not ($compatHadValue -and $compatPrevious -match '(?i)(?:^|\s)DWM8And16BitMitigation(?:\s|$)')) {
            $newLayer = if ($compatHadValue -and $compatPrevious.Trim()) {
                $compatPrevious.Trim() + ' DWM8And16BitMitigation'
            } else {
                '~ DWM8And16BitMitigation'
            }
            New-ItemProperty -LiteralPath $compatKey -Name $targetExecutable -PropertyType String -Value $newLayer -Force -ErrorAction Stop | Out-Null
            $compatChanged = $true
        }
    }

    $activeCdRoot = $null
    if ($MountedDiscAudio) {
        $discOne = [IO.DriveInfo]::GetDrives() |
            Where-Object {
                $_.DriveType -eq [IO.DriveType]::CDRom -and
                $_.IsReady -and
                (Test-Path -LiteralPath (Join-Path $_.RootDirectory.FullName 'G3CD_1'))
            } |
            Select-Object -First 1
        if (-not $discOne) {
            throw 'Mounted Disc 1 was not found. Mount the original Disc 1 image and try again.'
        }
        $activeCdRoot = $discOne.RootDirectory.FullName
    }
    else {
        Initialize-LocalCd
        foreach ($candidate in @('R', 'S', 'T', 'U', 'V', 'W', 'X', 'Y', 'Z')) {
            if (-not (Test-Path "${candidate}:\" -ErrorAction SilentlyContinue)) {
                $virtualDrive = $candidate
                break
            }
        }
        if (-not $virtualDrive) {
            throw 'No free drive letter was available for the local CD view.'
        }

        & "$env:SystemRoot\System32\subst.exe" "${virtualDrive}:" $localCdDirectory
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path "${virtualDrive}:\G3CD_0")) {
            throw 'Windows could not create the temporary local CD drive.'
        }
        $activeCdRoot = "${virtualDrive}:\"
    }

    $registry = Open-GameRegistryKey
    $currentCdRoot = [byte[]]$registry.Key.GetValue(
        'CDRoot',
        $null,
        [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames
    )
    if (-not $currentCdRoot) {
        throw 'The installed CDRoot value is empty.'
    }

    $restoreCdRoot = $currentCdRoot

    $temporaryCdRoot = [Text.Encoding]::ASCII.GetBytes("${activeCdRoot}`0")
    $registry.Key.SetValue(
        'CDRoot',
        $temporaryCdRoot,
        [Microsoft.Win32.RegistryValueKind]::Binary
    )
    $registryChanged = $true

    if ($Windowed) {
        $restoreAllowWindowMode = [byte[]]$registry.Key.GetValue(
            'AllowWindowMode',
            [byte[]](0, 0, 0, 0),
            [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames
        )
        $registry.Key.SetValue(
            'AllowWindowMode',
            [byte[]](1, 0, 0, 0),
            [Microsoft.Win32.RegistryValueKind]::Binary
        )
        $allowWindowModeChanged = $true
    }

    $launchStarted = (Get-Date).AddSeconds(-2)
    Start-Process -FilePath $localeEmulator `
        -ArgumentList @('-runas', $localeProfile, ('"' + $targetExecutable + '"')) `
        -WorkingDirectory (Split-Path -Parent $localeEmulator) | Out-Null

    $deadline = (Get-Date).AddSeconds(30)
    $game = $null

    while ((Get-Date) -lt $deadline -and -not $game) {
        Start-Sleep -Milliseconds 20
        $game = Get-Process -Name $targetProcessName -ErrorAction SilentlyContinue |
            Where-Object {
                $_.StartTime -ge $launchStarted
            } |
            Sort-Object StartTime -Descending |
            Select-Object -First 1
    }

    if (-not $game) {
        throw 'The Genesis III process did not start.'
    }

    & $python $monitor $game.Id --game-directory $gameDirectory
}
catch {
    Show-LauncherMessage $_.Exception.Message
    exit 4
}
finally {
    if ($allowWindowModeChanged -and $registry -and $restoreAllowWindowMode) {
        $registry.Key.SetValue(
            'AllowWindowMode',
            $restoreAllowWindowMode,
            [Microsoft.Win32.RegistryValueKind]::Binary
        )
    }
    if ($registryChanged -and $registry -and $restoreCdRoot) {
        $registry.Key.SetValue(
            'CDRoot',
            $restoreCdRoot,
            [Microsoft.Win32.RegistryValueKind]::Binary
        )
    }
    if ($registry) {
        $registry.Key.Dispose()
        $registry.Base.Dispose()
    }
    if ($virtualDrive) {
        & "$env:SystemRoot\System32\subst.exe" "${virtualDrive}:" /D | Out-Null
    }
    if ($compatChanged) {
        try {
            if ($compatHadValue) {
                Set-ItemProperty -LiteralPath $compatKey -Name $targetExecutable -Value $compatPrevious -ErrorAction Stop
            } else {
                Remove-ItemProperty -LiteralPath $compatKey -Name $targetExecutable -ErrorAction Stop
            }
        } catch {
            Write-Warning "Could not restore compatibility layer for $targetExecutable : $($_.Exception.Message)"
        }
    }
    if ($ddrawCompatConfigInstalled) {
        Remove-Item -LiteralPath $ddrawCompatConfigTarget -Force -ErrorAction SilentlyContinue
    }
    if ($ddrawCompatInstalled) {
        Remove-Item -LiteralPath $ddrawCompatTarget -Force -ErrorAction SilentlyContinue
    }
    if ($Windowed -and (Test-Path -LiteralPath $windowedExecutable -PathType Leaf)) {
        Remove-Item -LiteralPath $windowedExecutable -Force -ErrorAction SilentlyContinue
    }
}
