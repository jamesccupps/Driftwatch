# Authenticode-sign one file as James Cupps, through Azure Artifact Signing (the account and certificate profile
# Slate, NoteForge and PingerPlot sign with), with an RFC 3161 timestamp so the signature stays valid after the
# short-lived certificate expires. The release workflow's sign job runs it for Driftwatch.exe, after azure/login has
# signed in with GitHub's OIDC token: no password or key anywhere. packaging/signing_tools.ps1 installs the module
# and the tools it signs with first, each pinned by SHA-256.
#
#   pwsh packaging/authenticode.ps1 <file>
param([Parameter(Mandatory)][string]$File)
$ErrorActionPreference = 'Stop'
# Invoke-ArtifactSigning takes only full paths (it throws "not rooted" on dist/Driftwatch.exe).
$File = (Resolve-Path -LiteralPath $File).ProviderPath

Import-Module ArtifactSigning -RequiredVersion 0.1.8
Invoke-ArtifactSigning -Endpoint 'https://eus.codesigning.azure.net/' `
    -CodeSigningAccountName 'SlateAccount' -CertificateProfileName 'Slate' `
    -Files $File -FileDigest SHA256 `
    -TimestampRfc3161 'http://timestamp.acs.microsoft.com' -TimestampDigest SHA256

# A signing failure must stop the build here, not surface as an unsigned file in the release.
$s = Get-AuthenticodeSignature -LiteralPath $File
if ($s.Status -ne 'Valid') { throw "$File isn't validly signed after signing: $($s.Status) $($s.StatusMessage)" }
Write-Host "$File signed by $($s.SignerCertificate.Subject)"
