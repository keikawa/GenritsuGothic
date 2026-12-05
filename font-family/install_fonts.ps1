# SPDX-License-Identifier: OFL-1.1
param()
$ErrorActionPreference = 'Stop'
$sourceDirectory = Join-Path $PSScriptRoot 'fonts'
$targetDirectory = Join-Path $env:LOCALAPPDATA 'Microsoft\Windows\Fonts'
$fontRegistry = 'HKCU:\Software\Microsoft\Windows NT\CurrentVersion\Fonts'
$build = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'verification\build-report.json') -Raw | ConvertFrom-Json
$fontFiles = @($build.fonts | ForEach-Object { $_.output })
$registryNames = @($build.fonts | ForEach-Object { "$($_.family) $($_.style) (TrueType)" })
# Keep report-controlled filenames within the dedicated font directory.
foreach ($name in $fontFiles) {
    if ($name -notmatch '^GenritsuGothic(?:P|Mono)?(?:Regular|Medium)-(?:Regular|Bold)\.ttf$') { throw "Unexpected output filename: $name" }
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
    if ($exists -and $previousHash -ne $hash) { throw "Different font at $target" }
    $registered = if (Test-Path -LiteralPath $fontRegistry) { (Get-Item -LiteralPath $fontRegistry).GetValue($registryNames[$i], $null) } else { $null }
    if ($registered -and $registered -ne $target) { throw "Conflicting registration: $registered" }
    $entries += [pscustomobject]@{ source=$source; target=$target; hash=$hash; exists=$exists; registered=$registered; name=$registryNames[$i]; changed=$false; loaded=$false }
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
try {
    foreach ($e in $entries) {
        if (-not $e.exists) {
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
            if (Test-Path -LiteralPath $e.target) { Remove-Item -LiteralPath $e.target }
        }
        if ($e.registered) { New-ItemProperty -LiteralPath $fontRegistry -Name $e.name -Value $e.registered -PropertyType String -Force | Out-Null }
        else { Remove-ItemProperty -LiteralPath $fontRegistry -Name $e.name -ErrorAction SilentlyContinue }
    }
    throw $failure
}
[UIntPtr]$broadcastResult = [UIntPtr]::Zero
$sent = [GenritsuFontInstall]::SendMessageTimeout([IntPtr]0xffff, 0x001D, [UIntPtr]::Zero, [IntPtr]::Zero, 2, 3000, [ref]$broadcastResult)
$report = [pscustomobject]@{ status='PASS'; version=$build.version; scope='current user'; installed_fonts=@($entries | ForEach-Object { [pscustomobject]@{ file=$_.target; sha256=$_.hash } }); font_change_broadcast=($sent -ne [IntPtr]::Zero) }
$report | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'verification\installation-report.json') -Encoding utf8
$report | ConvertTo-Json -Depth 6
