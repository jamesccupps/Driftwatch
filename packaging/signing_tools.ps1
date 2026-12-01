# Installs what packaging/authenticode.ps1 signs with, every file checked against a SHA-256 written here:
# Microsoft's ArtifactSigning module from the PowerShell Gallery, and the three NuGet packages that module would
# otherwise download by version number the first time it runs (signtool from the Windows SDK build tools, the
# Artifact Signing client library signtool loads, and Microsoft's sign CLI, which .exe files don't use but the module
# checks for). Each hash was checked against the SHA-512 the PowerShell Gallery and nuget.org publish for that
# version (2026-12-01). The release workflow's sign job runs this before signing.
#
#   pwsh packaging/signing_tools.ps1
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
Add-Type -AssemblyName System.IO.Compression.FileSystem

$modules = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'PowerShell\Modules'
$tools = Join-Path $env:LOCALAPPDATA 'ArtifactSigning'

function Get-Pinned([string]$Url, [string]$Sha256, [string]$Into) {
    $file = Join-Path ([IO.Path]::GetTempPath()) ([IO.Path]::GetRandomFileName())
    Invoke-WebRequest -Uri $Url -OutFile $file -UseBasicParsing
    $got = (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($got -ne $Sha256) { throw "$Url : SHA-256 $got, expected $Sha256" }
    if (Test-Path -LiteralPath $Into) { Remove-Item -LiteralPath $Into -Recurse -Force }
    [IO.Compression.ZipFile]::ExtractToDirectory($file, $Into)
    Remove-Item -LiteralPath $file
    Write-Host "$Into : SHA-256 checked"
}

Get-Pinned 'https://www.powershellgallery.com/api/v2/package/ArtifactSigning/0.1.8' `
    '3221344b8c627915d3870f23e80816f31a5d8c2bae1d7c0cdd6c9652f6c4e089' `
    (Join-Path $modules 'ArtifactSigning\0.1.8')

# Where the module's Get-PackageInfo looks for each package (%LOCALAPPDATA%\ArtifactSigning\<name>\<name>.<version>).
foreach ($p in @(
        @('Microsoft.Windows.SDK.BuildTools', '10.0.26100.4188', '180deb372659029864c10a0c04787833234d64aacd1d2c0661d2c00295d8e022'),
        @('Microsoft.ArtifactSigning.Client', '1.0.128', '74bd7d27e6ce1051409c38d9b46bc8df0400ecd643d51ffbf2ac00869061e40b'),
        @('sign', '0.9.1-beta.26227.3', '34fd0d4aeabdbc363a48883881865b4dd65e6c11ba916028082fa23f3e1b1ba1'))) {
    $name, $version, $sha = $p
    $id = $name.ToLowerInvariant(); $v = $version.ToLowerInvariant()
    Get-Pinned "https://api.nuget.org/v3-flatcontainer/$id/$v/$id.$v.nupkg" $sha `
        (Join-Path $tools "$name\$name.$version")
}

# The module downloads any package it doesn't find where it looks. Ask the module itself where it looks, and stop
# here if a file it signs with isn't there: otherwise it would fetch an unchecked copy at signing time.
Import-Module ArtifactSigning -RequiredVersion 0.1.8
$where = & (Get-Module ArtifactSigning) {
    @{
        'signtool.exe'               = (Get-BuildToolsPackageInfo).ContentPath
        'Azure.CodeSigning.Dlib.dll' = (Get-ArtifactSigningPackageInfo).ContentPath
        'sign.dll'                   = (Get-SignCliPackageInfo).ContentPath
    }
}
foreach ($f in $where.Keys) {
    $path = Join-Path $where[$f] $f
    if (-not (Test-Path -LiteralPath $path)) { throw "The module would download $f : $path isn't there" }
    Write-Host "The module will use $path"
}
