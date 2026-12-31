param(
    [Parameter(Mandatory=$true)][string]$Application,
    [Parameter(Mandatory=$true)][string]$Session,
    [Parameter(Mandatory=$true)][string]$PipeName,
    [switch]$FromSource
)
$ErrorActionPreference = 'Stop'
$arguments = '--xbox-session "' + $Session + '" "' + $PipeName + '"'
if ($FromSource) {
    $entry = Join-Path (Split-Path -Parent $PSScriptRoot) 'main.py'
    $arguments = '"' + $entry + '" ' + $arguments
}
Invoke-CommandInDesktopPackage -PackageFamilyName 'Microsoft.GamingApp_8wekyb3d8bbwe' -AppId 'Microsoft.Xbox.App' -Command $Application -Args $arguments -PreventBreakaway -ErrorAction Stop
