[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$AppDir,
    [Parameter(Mandatory=$true)][ValidateSet('chimster','foundry','media')][string]$Product,
    [Parameter(Mandatory=$true)][string]$InstallDir
)
$ErrorActionPreference = 'Stop'
$log = Join-Path $InstallDir 'setup.log'
$initialPath = $env:Path
$transcript = $false

function Refresh-ProcessPath {
    $machine = [Environment]::GetEnvironmentVariable('Path','Machine')
    $user = [Environment]::GetEnvironmentVariable('Path','User')
    $links = Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Links'
    $env:Path = (@($initialPath, $machine, $user, $links) | Where-Object { $_ }) -join ';'
}

function Test-Python([string]$Exe, [string[]]$Prefix=@()) {
    try {
        $path = & $Exe @Prefix -c 'import sys; assert sys.maxsize > 2**32 and sys.version_info[:2] in ((3,11),(3,12)); print(sys.executable)' 2>$null
        if ($LASTEXITCODE -eq 0 -and $path -and (Test-Path -LiteralPath ($path | Select-Object -Last 1))) {
            return ($path | Select-Object -Last 1)
        }
    } catch {}
    return $null
}

function Find-Python {
    Refresh-ProcessPath
    $py = Get-Command py.exe -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($py) {
        foreach ($version in @('-3.12','-3.11')) {
            $found = Test-Python $py.Source @($version)
            if ($found) { return $found }
        }
    }
    $candidates = @(
        (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe'),
        (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python311\python.exe'),
        (Join-Path $env:ProgramFiles 'Python312\python.exe'),
        (Join-Path $env:ProgramFiles 'Python311\python.exe')
    )
    $candidates += @(Get-Command python.exe -All -ErrorAction SilentlyContinue | ForEach-Object { $_.Source })
    foreach ($exe in $candidates) {
        if ($exe -and $exe -notlike '*\WindowsApps\python.exe' -and (Test-Path -LiteralPath $exe)) {
            $found = Test-Python $exe
            if ($found) { return $found }
        }
    }
    return $null
}

function Invoke-Native([string]$Exe,[string[]]$Arguments) {
    & $Exe @Arguments | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "Command failed (exit $LASTEXITCODE): $Exe" }
}

function Install-WithWinget([string]$Id,[string[]]$Extra=@()) {
    Refresh-ProcessPath
    $winget = Get-Command winget.exe -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $winget) {
        throw 'Windows Package Manager (winget) is unavailable. Install or update Microsoft App Installer, then rerun Setup.'
    }
    Write-Host "Installing prerequisite: $Id"
    $arguments = @('install','--id',$Id,'--exact','--silent','--accept-package-agreements','--accept-source-agreements','--disable-interactivity') + $Extra
    & $winget.Source @arguments | Out-Host
    $code = $LASTEXITCODE
    Refresh-ProcessPath
    if ($code -ne 0) { Write-Warning "winget returned $code. Checking whether the prerequisite is usable." }
}

try {
    Start-Transcript -LiteralPath $log -Force | Out-Null
    $transcript = $true
    Set-Location -LiteralPath $AppDir
    Write-Host "Preparing $Product; this may take several minutes."
    $python = Find-Python
    if (-not $python) {
        Install-WithWinget 'Python.Python.3.12' @('--scope','user','--architecture','x64')
        $python = Find-Python
    }
    if (-not $python) { throw 'Python 3.11/3.12 x64 could not be located after setup. See https://www.python.org/downloads/windows/ and rerun this installer.' }
    Write-Host "Using Python: $python"
    $venv = Join-Path $AppDir '.venv'
    $venvPython = Join-Path $venv 'Scripts\python.exe'
    if ((Test-Path -LiteralPath $venvPython) -and -not (Test-Python $venvPython)) {
        # This is the installer-owned virtual environment, not a project folder.
        Remove-Item -LiteralPath $venv -Recurse -Force
    }
    if (-not (Test-Path -LiteralPath $venvPython)) { Invoke-Native $python @('-m','venv',$venv) }
    if (-not (Test-Path -LiteralPath (Join-Path $venv 'Scripts\pythonw.exe'))) { throw 'Python virtual environment was not created correctly.' }

    switch ($Product) {
        'chimster' {
            Invoke-Native $venvPython @('-m','pip','install','--disable-pip-version-check','--upgrade','.[windows-runtime]')
            Invoke-Native $venvPython @('-c','import tkinter, chimster, panda3d.core')
        }
        'foundry' {
            Invoke-Native $venvPython @('-m','pip','install','--disable-pip-version-check','--upgrade','.[desktop,runtime]')
            Invoke-Native $venvPython @('-c','import foundry, panda3d.core; from PySide6.QtWidgets import QApplication')
        }
        'media' {
            Refresh-ProcessPath
            if (-not (Get-Command ffmpeg.exe -ErrorAction SilentlyContinue) -or -not (Get-Command ffprobe.exe -ErrorAction SilentlyContinue)) {
                Install-WithWinget 'Gyan.FFmpeg'
            }
            Refresh-ProcessPath
            $ffmpeg = Get-Command ffmpeg.exe -ErrorAction SilentlyContinue | Select-Object -First 1
            $ffprobe = Get-Command ffprobe.exe -ErrorAction SilentlyContinue | Select-Object -First 1
            if (-not $ffmpeg -or -not $ffprobe) { throw 'FFmpeg/FFprobe could not be found after setup. Install FFmpeg from https://ffmpeg.org/download.html and rerun this installer.' }
            Invoke-Native $ffmpeg.Source @('-version')
            Invoke-Native $ffprobe.Source @('-version')
            Invoke-Native $venvPython @('-m','pip','install','--disable-pip-version-check','--upgrade','google-api-python-client','google-auth-oauthlib')
            Invoke-Native $venvPython @('-c','import tkinter, studio, googleapiclient, google_auth_oauthlib')
            # Record the upstream installation path for launchers, even when Explorer
            # has not refreshed PATH yet. The installed launch script reads this file.
            [System.IO.File]::WriteAllText((Join-Path $AppDir 'ffmpeg-directory.txt'), (Split-Path -Parent $ffmpeg.Source))
        }
    }
    Write-Host 'Installation dependencies verified.'
    exit 0
} catch {
    Write-Host ("ERROR: " + $_.Exception.Message)
    exit 1
} finally {
    if ($transcript) { try { Stop-Transcript | Out-Null } catch {} }
}
