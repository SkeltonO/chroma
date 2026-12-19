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
    [switch]$BundleOnly,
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

# Windows PowerShell 5.1 Remove-Item -Recurse and Copy-Item -Recurse can follow
# junctions/reparse points out of the tree. Refuse any tree that contains one.
function Assert-NoReparse($Path) {
    $Item = Get-Item -LiteralPath $Path -Force -ErrorAction SilentlyContinue
    if (-not $Item) { return }
    if (($Item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
        Fail "refusing to touch reparse point $Path"
    }
    if ($Item.PSIsContainer) {
        $Bad = Get-ChildItem -LiteralPath $Path -Recurse -Force -ErrorAction SilentlyContinue |
               Where-Object { ($_.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0 } |
               Select-Object -First 1
        if ($Bad) { Fail "refusing to recurse through reparse point $($Bad.FullName)" }
    }
}

if ($Help) { Write-Usage; exit 0 }
if ($BundleOnly -and ($User -or $Uninstall -or $DryRun)) { Fail 'Invalid bundle-only options.' }
$ElevatedInstall = $false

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

# Keep user files in the invoking account even if UAC requests different credentials.
$ToolsSrc = Join-Path $Root 'Tools'
$ToolsDst = Join-Path $DataDir 'Tools'
$ToolFiles = @()
if (-not $BundleOnly -and (Test-Path -LiteralPath $ToolsSrc -PathType Container)) {
    Assert-NoReparse $ToolsSrc
    Assert-NoReparse $ToolsDst
    $ToolFiles = @(Get-ChildItem -LiteralPath $ToolsSrc -Recurse -File -Force)
}
function Sync-Tools {
    foreach ($file in $ToolFiles) {
        $relative = $file.FullName.Substring($ToolsSrc.Length + 1)
        $dst = Join-Path $ToolsDst $relative
        if ($DryRun) { Write-Host "Tools      $dst"; continue }
        $hash = (Get-FileHash -LiteralPath $file.FullName).Hash
        if ($Uninstall) {
            if ((Test-Path -LiteralPath $dst -PathType Leaf) -and
                (Get-FileHash -LiteralPath $dst).Hash -eq $hash) {
                Remove-Item -LiteralPath $dst -Force
            }
        } else {
            if ($relative -like 'presets\*' -and (Test-Path -LiteralPath $dst -PathType Leaf) -and
                (Get-FileHash -LiteralPath $dst).Hash -ne $hash) {
                Write-Host "Left custom preset in place: $dst"
                continue
            }
            [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($dst)) | Out-Null
            if (Test-Path -LiteralPath $dst -PathType Leaf) { Remove-Item -LiteralPath $dst -Force }
            Copy-Item -LiteralPath $file.FullName -Destination $dst
            if ((Get-FileHash -LiteralPath $dst).Hash -ne $hash) { Fail "Tools verification failed for $relative" }
        }
    }
    if ($ToolFiles.Count) { Write-Host "Tools      $ToolsDst" }
}

if ($Uninstall) {
    # Check elevation before deleting anything: a denied prompt must not leave
    # the DCTLs removed while the bundle is still installed.
    if (-not $User -and (Test-Path -LiteralPath $Target)) {
        $IsAdmin = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
        if (-not $DryRun -and -not $IsAdmin) { Fail "administrator rights are needed to remove $Target" }
    }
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
        Assert-NoReparse $Target
        if (-not $DryRun) { Remove-Item -LiteralPath $Target -Recurse -Force }
        Write-Host "OpenFX     removed $Target"
    }

    Sync-Tools
    foreach ($name in @('FilmLab-Guide.pdf', 'README.md', 'LICENSE', 'NOTICE')) {
        $doc = Join-Path $DataDir $name
        if ((Test-Path -LiteralPath $doc -PathType Leaf) -and -not $DryRun) {
            $src = Join-Path $Root $name
            if ($name -eq 'FilmLab-Guide.pdf') { $src = Join-Path $Root 'docs\FilmLab-Guide.pdf' }
            if ((Test-Path -LiteralPath $src -PathType Leaf) -and
                (Get-FileHash -LiteralPath $src).Hash -eq (Get-FileHash -LiteralPath $doc).Hash) {
                Remove-Item -LiteralPath $doc -Force
            }
        }
    }
    Write-Host "Docs       removed from $DataDir (backups kept in $DataDir\Backups)"
    Write-Host
    Write-Host 'Done. Restart DaVinci Resolve if it is running.'
    exit 0
}

if ($Dctls.Count -eq 0) { Fail "no DCTLs next to this script at $DctlSrc" }
foreach ($d in $Dctls) {
    if (($d.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
        Fail "refusing to install from reparse point $($d.FullName)"
    }
}
if (-not $User -and -not (Test-Path -LiteralPath $Bundle -PathType Container)) {
    Fail "FilmLab.ofx.bundle not found next to this script at $Bundle"
}
if (-not $User) {
    Assert-NoReparse $Bundle
    $Bin = Join-Path $Bundle 'Contents\Win64\FilmLab.ofx'
    if (-not (Test-Path -LiteralPath $Bin -PathType Leaf) -or (Get-Item -LiteralPath $Bin).Length -eq 0) {
        Fail 'Missing Win64 binary. Download the Windows x64 archive.'
    }
}
if (-not $BundleOnly -and -not (Test-Path -LiteralPath $LutDir -PathType Container)) {
    Write-Host "FilmLab installer: Resolve's LUT folder was not found at:" -ForegroundColor Yellow
    Write-Host "  $LutDir"
    Write-Host 'Launch DaVinci Resolve once so it creates its folders, then run this again.'
    Write-Host 'Or point FILMLAB_LUT_DIR at your Resolve LUT folder.'
    exit 2
}

if (-not $User) {
    $IsAdmin = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
    if (-not $DryRun -and -not $IsAdmin) {
        if ($BundleOnly) { Fail 'Could not elevate the OpenFX installer.' }
        $arguments = '-NoProfile -ExecutionPolicy Bypass -File "' + $PSCommandPath + '" -BundleOnly'
        $child = Start-Process -FilePath (Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe') -ArgumentList $arguments -Verb RunAs -Wait -PassThru
        if ($child.ExitCode -ne 0) { Fail 'OpenFX installation was cancelled or failed.' }
        $User = $true
        $ElevatedInstall = $true
    }
}

if (-not $User) {
    if (Test-Path -LiteralPath $Target) {
        Assert-NoReparse $Target
        $Stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
        $Backup = Join-Path $DataDir "Backups\FilmLab.ofx.bundle-$Stamp"
        $n = 1
        while (Test-Path -LiteralPath $Backup) {
            $Backup = Join-Path $DataDir "Backups\FilmLab.ofx.bundle-$Stamp-$n"
            $n++
        }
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
    if ($BundleOnly) {
        $installedBin = Join-Path $Target 'Contents\Win64\FilmLab.ofx'
        if ((Get-FileHash -LiteralPath $Bin).Hash -ne (Get-FileHash -LiteralPath $installedBin).Hash) {
            Fail 'OpenFX binary verification failed.'
        }
        exit 0
    }
} elseif ($ElevatedInstall) {
    Write-Host "OpenFX     installed and verified at $Target"
} else {
    Write-Host 'OpenFX     skipped (-User); run install.ps1 without -User to add the plugin'
}

# DCTLs always go to the user's LUT folder, which needs no admin rights.
foreach ($d in $Dctls) {
    if (-not $DryRun) {
        $dst = Join-Path $LutDir $d.Name
        # unlink first so a destination symlink is replaced, not followed
        if (Test-Path -LiteralPath $dst) { Remove-Item -LiteralPath $dst -Force }
        Copy-Item -LiteralPath $d.FullName -Destination $dst -Force
    }
}
Write-Host "DCTLs      -> $LutDir  ($($Dctls.Count) files)"

Sync-Tools
if (-not $DryRun) {
    New-Item -ItemType Directory -Force -Path $DataDir | Out-Null
    foreach ($rel in @('docs\FilmLab-Guide.pdf', 'README.md', 'LICENSE', 'NOTICE')) {
        $src = Join-Path $Root $rel
        if (Test-Path -LiteralPath $src -PathType Leaf) {
            $dst = Join-Path $DataDir (Split-Path -Leaf $src)
            if (Test-Path -LiteralPath $dst) { Remove-Item -LiteralPath $dst -Force }
            Copy-Item -LiteralPath $src -Destination $dst -Force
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
