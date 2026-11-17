# Convenience entrypoint for choosing a private disc soundtrack before launch.
# No auto hot-switch during gameplay. Never touches the pristine source game.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)]
    [ValidateSet(0,1,2,3)]
    [int]$Disc,
    [string]$Game = "E:\Games\Genesis3part1_NativeTest",
    [string]$AudioState = "C:\Temp\Genesis3-cdda-install-state",
    [string]$Wrapper = "C:\Temp\DirectWinMM-x86\winmm.dll",
    [string]$TracksTemplate = 'C:\Temp\Genesis3-private-CDDA-Disc{disc}',
    [switch]$PlanOnly
)
$ErrorActionPreference = "Stop"
$selector = Join-Path $PSScriptRoot "native_audio_switch.py"
$launcher = Join-Path $PSScriptRoot "test_native_transitions_windowed.cmd"
if (-not (Test-Path -LiteralPath $selector -PathType Leaf)) {
    throw "Missing native audio selector: $selector"
}
$argsList = @(
    "-3", $selector,
    "--game", $Game,
    "--state", $AudioState,
    "--wrapper", $Wrapper,
    "--tracks-template", $TracksTemplate,
    "--disc", [string]$Disc
)
if (-not $PlanOnly) { $argsList += "--apply" }
& py @argsList
if ($LASTEXITCODE -ne 0) {
    throw "Audio selection failed. The game was not launched."
}
if ($PlanOnly) {
    Write-Host "Dry-run only: no files modified and game not launched." -ForegroundColor Cyan
    return
}
Write-Host "Disc $Disc audio staged and verified. Starting the existing windowed native helper." -ForegroundColor Green
& $launcher
if ($LASTEXITCODE -ne 0) {
    throw "Native launcher returned an error ($LASTEXITCODE); inspect the helper output."
}
