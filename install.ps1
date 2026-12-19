# FilmLab installer for Windows.
#
#   .\install.ps1              install the OpenFX bundle, the DCTLs and the guide
#   .\install.ps1 -User        DCTLs and guide for this user only; no admin
#   .\install.ps1 -DryRun      print every copy and removal, change nothing
#   .\install.ps1 -Uninstall   remove the files this installer placed
#   .\install.ps1 -Help
#
# Run it from the unzipped release, next to FilmLab.ofx.bundle\ and dctl\.
# Double-click install.cmd to run this without opening PowerShell yourself.
#
# Paths can be pointed elsewhere in the environment:
#   FILMLAB_OFX_DIR   plugin folder (default %ProgramFiles%\Common Files\OFX\Plugins)
#   FILMLAB_LUT_DIR   LUT folder    (default %APPDATA%\Blackmagic Design\DaVinci Resolve\Support\LUT)
#   FILMLAB_DATA_DIR  guide folder  (default %LOCALAPPDATA%\FilmLab)

param(
    [switch]$User,
    [switch]$DryRun,
    [switch]$Uninstall,
    [switch]$Help
)

$ErrorActionPreference = 'Stop'

function Write-Usage {
    @'
FilmLab installer for Windows.

  .\install.ps1              install the OpenFX bundle, the DCTLs and the guide
  .\install.ps1 -User        DCTLs and guide for this user only; no admin
  .\install.ps1 -DryRun      print every copy and removal, change nothing
  .\install.ps1 -Uninstall   remove the files this installer placed
  .\install.ps1 -Help

Run it from the unzipped release, next to FilmLab.ofx.bundle\ and dctl\.
Double-click install.cmd to run this without opening PowerShell yourself.

Paths can be pointed elsewhere in the environment:
  FILMLAB_OFX_DIR   plugin folder (default %ProgramFiles%\Common Files\OFX\Plugins)
  FILMLAB_LUT_DIR   LUT folder    (default %APPDATA%\Blackmagic Design\DaVinci Resolve\Support\LUT)
  FILMLAB_DATA_DIR  guide folder  (default %LOCALAPPDATA%\FilmLab)
'@ | Write-Host
}

function Fail($message) {
    [Console]::Error.WriteLine("FilmLab installer: $message")
    exit 1
}

if ($Help) { Write-Usage; exit 0 }

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Bundle = Join-Path $Root 'FilmLab.ofx.bundle'
$DctlSrc = Join-Path $Root 'dctl'

if ($env:FILMLAB_OFX_DIR) { $OfxDir = $env:FILMLAB_OFX_DIR }
else { $OfxDir = Join-Path $env:ProgramFiles 'Common Files\OFX\Plugins' }

if ($env:FILMLAB_LUT_DIR) { $LutDir = $env:FILMLAB_LUT_DIR }
else { $LutDir = Join-Path $env:APPDATA 'Blackmagic Design\DaVinci Resolve\Support\LUT' }

if ($env:FILMLAB_DATA_DIR) { $DataDir = $env:FILMLAB_DATA_DIR }
else { $DataDir = Join-Path $env:LOCALAPPDATA 'FilmLab' }

$Target = Join-Path $OfxDir 'FilmLab.ofx.bundle'
$Dctls = @(Get-ChildItem -LiteralPath $DctlSrc -Filter *.dctl -File -ErrorAction SilentlyContinue)

if ($DryRun) { Write-Host '(dry run - nothing is written)' }

if ($Uninstall) {
    $removed = 0
    if (Test-Path -LiteralPath $LutDir -PathType Container) {
        foreach ($d in $Dctls) {
            $dst = Join-Path $LutDir $d.Name
            if (-not (Test-Path -LiteralPath $dst -PathType Leaf)) { continue }
            $same = (Get-FileHash -LiteralPath $d.FullName).Hash -eq (Get-FileHash -LiteralPath $dst).Hash
            if ($same) {
                if (-not $DryRun) { Remove-Item -LiteralPath $dst -Force }
                $removed++
            } else {
                Write-Host "Left modified DCTL in place: $dst"
            }
        }
    }
    Write-Host "DCTLs      removed $removed from $LutDir"

    if (-not $User -and (Test-Path -LiteralPath $Target)) {
        $IsAdmin = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
        if (-not $IsAdmin) { Fail "administrator rights are needed to remove $Target" }
        if (-not $DryRun) { Remove-Item -LiteralPath $Target -Recurse -Force }
        Write-Host "OpenFX     removed $Target"
    }

    foreach ($name in @('FilmLab-Guide.pdf', 'README.md', 'LICENSE', 'NOTICE')) {
        $doc = Join-Path $DataDir $name
        if ((Test-Path -LiteralPath $doc -PathType Leaf) -and -not $DryRun) {
            Remove-Item -LiteralPath $doc -Force
        }
    }
    Write-Host "Docs       removed from $DataDir (backups kept in $DataDir\Backups)"
    Write-Host
    Write-Host 'Done. Restart DaVinci Resolve if it is running.'
    exit 0
}

if ($Dctls.Count -eq 0) { Fail "no DCTLs next to this script at $DctlSrc" }
if (-not $User -and -not (Test-Path -LiteralPath $Bundle -PathType Container)) {
    Fail "FilmLab.ofx.bundle not found next to this script at $Bundle"
}
if (-not (Test-Path -LiteralPath $LutDir -PathType Container)) {
    Write-Host "FilmLab installer: Resolve's LUT folder was not found at:" -ForegroundColor Yellow
    Write-Host "  $LutDir"
    Write-Host 'Launch DaVinci Resolve once so it creates its folders, then run this again.'
    Write-Host 'Or point FILMLAB_LUT_DIR at your Resolve LUT folder.'
    exit 2
}

if (-not $User) {
    $IsAdmin = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
    if (-not $IsAdmin) {
        Write-Host 'FilmLab installer: administrator rights are needed for the OpenFX folder.'
        Write-Host 'Close this window, right-click PowerShell and choose Run as administrator.'
        Write-Host 'Or run install.ps1 -User for the DCTLs only, with no admin rights.'
        exit 1
    }
}

# DCTLs always go to the user's LUT folder, which needs no admin rights.
foreach ($d in $Dctls) {
    if (-not $DryRun) { Copy-Item -LiteralPath $d.FullName -Destination $LutDir -Force }
}
Write-Host "DCTLs      -> $LutDir  ($($Dctls.Count) files)"

if (-not $User) {
    if (Test-Path -LiteralPath $Target) {
        $Stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
        $Backup = Join-Path $DataDir "Backups\FilmLab.ofx.bundle-$Stamp"
        if (-not $DryRun) {
            New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Backup) | Out-Null
            Copy-Item -LiteralPath $Target -Destination $Backup -Recurse -Force
        }
        Write-Host "Backup     -> $Backup"
    }
    if (-not $DryRun) {
        New-Item -ItemType Directory -Force -Path $OfxDir | Out-Null
        if (Test-Path -LiteralPath $Target) { Remove-Item -LiteralPath $Target -Recurse -Force }
        Copy-Item -LiteralPath $Bundle -Destination $Target -Recurse -Force
    }
    Write-Host "OpenFX     -> $Target"
} else {
    Write-Host 'OpenFX     skipped (-User); run install.ps1 without -User to add the plugin'
}

if (-not $DryRun) {
    New-Item -ItemType Directory -Force -Path $DataDir | Out-Null
    foreach ($rel in @('docs\FilmLab-Guide.pdf', 'README.md', 'LICENSE', 'NOTICE')) {
        $src = Join-Path $Root $rel
        if (Test-Path -LiteralPath $src -PathType Leaf) {
            Copy-Item -LiteralPath $src -Destination (Join-Path $DataDir (Split-Path -Leaf $src)) -Force
        }
    }
}
Write-Host "Guide      -> $DataDir"

if (-not $DryRun) {
    $installed = 0
    foreach ($d in $Dctls) {
        $dst = Join-Path $LutDir $d.Name
        if ((Test-Path -LiteralPath $dst -PathType Leaf) -and
            ((Get-FileHash -LiteralPath $d.FullName).Hash -eq (Get-FileHash -LiteralPath $dst).Hash)) {
            $installed++
        }
    }
    if ($installed -ne $Dctls.Count) {
        [Console]::Error.WriteLine("FilmLab installer: verification failed, $installed of $($Dctls.Count) DCTLs landed.")
        exit 3
    }
    Write-Host "Verified   $installed/$($Dctls.Count) DCTLs match this release"

    if (-not $User) {
        $sourceBin = Get-ChildItem -LiteralPath (Join-Path $Bundle 'Contents') -Recurse -File -Filter 'FilmLab.ofx' -ErrorAction SilentlyContinue | Select-Object -First 1
        $targetBin = Get-ChildItem -LiteralPath (Join-Path $Target 'Contents') -Recurse -File -Filter 'FilmLab.ofx' -ErrorAction SilentlyContinue | Select-Object -First 1
        if (-not $sourceBin -or -not $targetBin -or
            ((Get-FileHash -LiteralPath $sourceBin.FullName).Hash -ne (Get-FileHash -LiteralPath $targetBin.FullName).Hash)) {
            [Console]::Error.WriteLine('FilmLab installer: verification failed, the OpenFX binary is missing or differs.')
            exit 3
        }
        Write-Host 'Verified   OpenFX bundle and binary are in place'
    }
}

Write-Host
Write-Host 'Done.'
Write-Host '  Restart DaVinci Resolve to load the OpenFX plugin.'
Write-Host '  DCTLs appear after: Project Settings > Colour Management > Refresh LUTs'
Write-Host "  Guide: $DataDir\FilmLab-Guide.pdf"
exit 0
