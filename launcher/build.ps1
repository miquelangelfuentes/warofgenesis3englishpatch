# Build script for G3Portable.exe (32-bit x86 Windows GUI launcher)
param(
    [ValidateSet('auto', 'zig', 'mingw', 'msvc')]
    [string]$Compiler = 'auto'
)

$ErrorActionPreference = 'Stop'

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$repoDir = Split-Path -Parent $scriptDir
$outDir = Join-Path $repoDir 'build\launcher'
$outExe = Join-Path $outDir 'G3Portable.exe'

New-Item -ItemType Directory -Force -Path $outDir | Out-Null

$sources = @(
    (Join-Path $scriptDir 'g3_portable.c'),
    (Join-Path $scriptDir 'g3_config.c'),
    (Join-Path $scriptDir 'g3_hooks.c'),
    (Join-Path $scriptDir 'g3_cdda.c')
)

function Find-Zig {
    if ($env:ZIG_EXE -and (Test-Path -LiteralPath $env:ZIG_EXE -PathType Leaf)) {
        return $env:ZIG_EXE
    }
    if (Test-Path -LiteralPath 'C:\Temp\toolchain\zig\zig.exe' -PathType Leaf) {
        return 'C:\Temp\toolchain\zig\zig.exe'
    }
    $found = Get-Command zig -ErrorAction SilentlyContinue
    if ($found) { return $found.Source }
    return $null
}

$selected = $Compiler
$zigExe = $null
$gcc = $null
$cl = $null

if ($selected -eq 'auto') {
    $zigExe = Find-Zig
    if ($zigExe) {
        $selected = 'zig'
    } else {
        $gcc = Get-Command i686-w64-mingw32-gcc -ErrorAction SilentlyContinue
        if ($gcc) {
            $selected = 'mingw'
        } else {
            $cl = Get-Command cl.exe -ErrorAction SilentlyContinue
            if ($cl) {
                $selected = 'msvc'
            }
        }
    }
} elseif ($selected -eq 'zig') {
    $zigExe = Find-Zig
} elseif ($selected -eq 'mingw') {
    $gcc = Get-Command i686-w64-mingw32-gcc -ErrorAction SilentlyContinue
} elseif ($selected -eq 'msvc') {
    $cl = Get-Command cl.exe -ErrorAction SilentlyContinue
}

switch ($selected) {
    'zig' {
        if (-not $zigExe) { throw 'Zig compiler not found.' }
        Write-Host "Building G3Portable.exe with Zig: $zigExe" -ForegroundColor Cyan
        & $zigExe cc -target x86-windows-gnu -std=c99 -O2 -Wall -Wextra -Werror '-Wl,--subsystem,windows' `
            @sources -o $outExe -lkernel32 -luser32 -lgdi32 -ladvapi32 -lshell32
        if ($LASTEXITCODE -ne 0) {
            throw "Zig build failed with exit code $LASTEXITCODE"
        }
    }
    'mingw' {
        if (-not $gcc) { throw 'i686-w64-mingw32-gcc not found.' }
        Write-Host "Building G3Portable.exe with MinGW: $($gcc.Source)" -ForegroundColor Cyan
        & $gcc.Source -std=c99 -O2 -Wall -Wextra -Werror -mwindows `
            @sources -o $outExe -lkernel32 -luser32 -lgdi32 -ladvapi32 -lshell32
        if ($LASTEXITCODE -ne 0) {
            throw "MinGW build failed with exit code $LASTEXITCODE"
        }
    }
    'msvc' {
        if (-not $cl) { throw 'cl.exe not found. Run from an x86 Visual Studio Developer prompt.' }
        Write-Host "Building G3Portable.exe with MSVC: $($cl.Source)" -ForegroundColor Cyan
        & $cl.Source /nologo /std:c11 /D_CRT_SECURE_NO_WARNINGS /O2 /W4 /WX `
            "/Fo$outDir\" "/Fe:$outExe" @sources `
            /link /SUBSYSTEM:WINDOWS kernel32.lib user32.lib gdi32.lib advapi32.lib shell32.lib
        if ($LASTEXITCODE -ne 0) {
            throw "MSVC build failed with exit code $LASTEXITCODE"
        }
    }
    default {
        throw 'No 32-bit C compiler found (checked ZIG_EXE, C:\Temp\toolchain\zig\zig.exe, zig, i686-w64-mingw32-gcc, cl.exe).'
    }
}

Write-Host "Built: $outExe" -ForegroundColor Green
