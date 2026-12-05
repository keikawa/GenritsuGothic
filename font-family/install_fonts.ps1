# SPDX-License-Identifier: OFL-1.1
param([switch]$Upgrade)
$ErrorActionPreference = 'Stop'
$sourceDirectory = Join-Path $PSScriptRoot 'fonts'
$targetDirectory = Join-Path $env:LOCALAPPDATA 'Microsoft\Windows\Fonts'
$backupRoot = Join-Path $env:LOCALAPPDATA 'GenritsuGothic\backup'
$fontRegistry = 'HKCU:\Software\Microsoft\Windows NT\CurrentVersion\Fonts'
$build = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'verification\build-report.json') -Raw | ConvertFrom-Json
$fontFiles = @($build.fonts | ForEach-Object { $_.output })
$registryNames = @($build.fonts | ForEach-Object { "$($_.family) $($_.style) (TrueType)" })
$knownVersions = @{
    'GenritsuGothic-Regular.ttf' = @{ '085313d085dfca351a706c705bb7cddce0ceb52e74329371c08d52122e51c1a0' = '1.300'; 'd1c7eac0c8cbd7f7c0cba4dc12d5365e6b1bf15161c8c59c6c7eb572bd7d5095' = '1.400' }
    'GenritsuGothic-Bold.ttf' = @{ '14dc6517931e25f0f79b85835dee152d3beed921dd52dfda923c400cba2fb71d' = '1.300'; '8ab8a4bf0f73fccb4bb4d1d3f1568b3d003f0eb03bf7d54b3a083627b0279771' = '1.400' }
    'GenritsuGothicP-Regular.ttf' = @{ 'b4ac23060c775d0f8db518fde3416746ac410837c287939860d76dafd5f5c03d' = '1.300'; '8b3b52caf3d0b4c50ddfc2392de8e3bd1da64de3c5893c0ddeba580d17e379ac' = '1.400' }
    'GenritsuGothicP-Bold.ttf' = @{ '41e619ebabef8d3965d2a4e3e92de5bbb145442037d00aa277e8abbf432ef645' = '1.300'; '2cc9d1acefefacd426840f1415c370f900b4ddfe79535c543f197d16e0fabb79' = '1.400' }
    'GenritsuGothicMono-Regular.ttf' = @{ 'c8d490684eddf0515815d4ecefe9f37c4a63357dd74f7cb376c6cc7bb386c3fc' = '1.300'; 'aca0ab42020a66278b7a0ce0a12efaf99cdd01e0b75395b1f6bfe2682a77c6e0' = '1.400' }
    'GenritsuGothicMono-Bold.ttf' = @{ '0702f7ad2aee68154b29d615bbd77396a36d7e5719affc75916b13550f281b43' = '1.300'; '4752ce88b24ab9ca5f3877f298ef3d45915c7a99542d08243a0b3021c702da83' = '1.400' }
}
# Keep report-controlled filenames within the dedicated font directory.
foreach ($name in $fontFiles) {
    if ($name -notmatch '^GenritsuGothic(?:P|Mono)?-(?:Regular|Bold)\.ttf$') { throw "Unexpected output filename: $name" }
}
if (@($fontFiles | Select-Object -Unique).Count -ne $fontFiles.Count) { throw 'Duplicate output filenames' }
$entries = @()
# Validate all fonts and backups before changing any installed font.
for ($i = 0; $i -lt $fontFiles.Count; $i++) {
    $source = Join-Path $sourceDirectory $fontFiles[$i]
    $target = Join-Path $targetDirectory $fontFiles[$i]
    $hash = (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLowerInvariant()
    $expected = @($build.fonts | Where-Object { $_.output -eq $fontFiles[$i] })
    if ($expected.Count -ne 1 -or $hash -ne $expected[0].output_sha256) { throw "Source does not match build report: $source" }
    $exists = Test-Path -LiteralPath $target -PathType Leaf
    $previousHash = if ($exists) { (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant() } else { $null }
    $replace = $exists -and $previousHash -ne $hash
    $oldVersion = $null
    if ($replace -and $knownVersions.ContainsKey($fontFiles[$i])) { $oldVersion = $knownVersions[$fontFiles[$i]][$previousHash] }
    if ($replace -and (-not $Upgrade -or -not $oldVersion)) { throw "Different font at $target; -Upgrade only accepts known v1.300/v1.400 files." }
    $backup = if ($oldVersion) { Join-Path (Join-Path $backupRoot $oldVersion) $fontFiles[$i] } else { $null }
    if ($replace -and (Test-Path -LiteralPath $backup) -and (Get-FileHash -LiteralPath $backup).Hash -ne $previousHash) { throw "Conflicting backup: $backup" }
    $registered = if (Test-Path -LiteralPath $fontRegistry) { (Get-Item -LiteralPath $fontRegistry).GetValue($registryNames[$i], $null) } else { $null }
    if ($registered -and $registered -ne $target) { throw "Conflicting registration: $registered" }
    $entries += [pscustomobject]@{ source=$source; target=$target; backup=$backup; hash=$hash; exists=$exists; replace=$replace; registered=$registered; name=$registryNames[$i]; changed=$false; loaded=$false; unloaded=$false }
}
if (-not ('GenritsuFontInstall' -as [type])) {
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class GenritsuFontInstall {
  [DllImport("gdi32.dll", CharSet=CharSet.Unicode)]
  public static extern int AddFontResourceEx(string name, uint flags, IntPtr reserved);
  [DllImport("gdi32.dll", CharSet=CharSet.Unicode)]
  public static extern bool RemoveFontResourceEx(string name, uint flags, IntPtr reserved);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)]
  public static extern IntPtr SendMessageTimeout(IntPtr hwnd, uint msg, UIntPtr wparam, IntPtr lparam, uint flags, uint timeout, out UIntPtr result);
}
'@
}
New-Item -ItemType Directory -Path $targetDirectory -Force | Out-Null
if (-not (Test-Path -LiteralPath $fontRegistry)) { New-Item -Path $fontRegistry -Force | Out-Null }
foreach ($e in $entries) {
    if ($e.replace) {
        New-Item -ItemType Directory -Path (Split-Path -Parent $e.backup) -Force | Out-Null
        if (-not (Test-Path -LiteralPath $e.backup)) { Copy-Item -LiteralPath $e.target -Destination $e.backup }
        if ((Get-FileHash -LiteralPath $e.backup).Hash -ne (Get-FileHash -LiteralPath $e.target).Hash) { throw 'Backup verification failed' }
    }
}
try {
    foreach ($e in $entries) {
        if ($e.replace) {
            for ($n=0; $n -lt 32; $n++) {
                if (-not [GenritsuFontInstall]::RemoveFontResourceEx($e.target, 0, [IntPtr]::Zero)) { break }
                $e.unloaded = $true
            }
        }
        if ($e.replace -or -not $e.exists) {
            $e.changed = $true
            Copy-Item -LiteralPath $e.source -Destination $e.target -Force
        }
        if ((Get-FileHash -LiteralPath $e.target).Hash -ne $e.hash) { throw 'Installed hash mismatch' }
        New-ItemProperty -LiteralPath $fontRegistry -Name $e.name -Value $e.target -PropertyType String -Force | Out-Null
        if ([GenritsuFontInstall]::AddFontResourceEx($e.target, 0, [IntPtr]::Zero) -eq 0) { throw "Windows could not load $($e.target)" }
        $e.loaded = $true
    }
} catch {
    $failure = $_
    foreach ($e in $entries) {
        if ($e.loaded) { [GenritsuFontInstall]::RemoveFontResourceEx($e.target, 0, [IntPtr]::Zero) | Out-Null }
        if ($e.changed) {
            if ($e.exists) { Copy-Item -LiteralPath $e.backup -Destination $e.target -Force }
            elseif (Test-Path -LiteralPath $e.target) { Remove-Item -LiteralPath $e.target }
        }
        if ($e.registered) { New-ItemProperty -LiteralPath $fontRegistry -Name $e.name -Value $e.registered -PropertyType String -Force | Out-Null }
        else { Remove-ItemProperty -LiteralPath $fontRegistry -Name $e.name -ErrorAction SilentlyContinue }
        if ($e.unloaded) { [GenritsuFontInstall]::AddFontResourceEx($e.target, 0, [IntPtr]::Zero) | Out-Null }
    }
    throw $failure
}
[UIntPtr]$broadcastResult = [UIntPtr]::Zero
$sent = [GenritsuFontInstall]::SendMessageTimeout([IntPtr]0xffff, 0x001D, [UIntPtr]::Zero, [IntPtr]::Zero, 2, 3000, [ref]$broadcastResult)
$report = [pscustomobject]@{ status='PASS'; version=$build.version; scope='current user'; installed_fonts=@($entries | ForEach-Object { [pscustomobject]@{ file=$_.target; sha256=$_.hash; upgraded=$_.replace } }); font_change_broadcast=($sent -ne [IntPtr]::Zero) }
$report | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'verification\installation-report.json') -Encoding utf8
$report | ConvertTo-Json -Depth 6
