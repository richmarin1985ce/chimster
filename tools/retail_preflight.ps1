# Read-only retail installation preflight. No game files or load order changed.
param(
    [Parameter(Mandatory=$true)][string]$GameRoot,
    [ValidateSet('NewVegas','Oblivion')][string]$Game = 'NewVegas'
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath $GameRoot).Path
$exe = if ($Game -eq 'NewVegas') { 'FalloutNV.exe' } else { 'Oblivion.exe' }
$master = if ($Game -eq 'NewVegas') { 'FalloutNV.esm' } else { 'Oblivion.esm' }
$paths = @((Join-Path $root $exe), (Join-Path (Join-Path $root 'Data') $master))
$files = @()
foreach ($path in $paths) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        $files += [pscustomobject]@{ path=$path; present=$false }
        continue
    }
    $item = Get-Item -LiteralPath $path
    $files += [pscustomobject]@{ path=$path; present=$true; bytes=$item.Length; sha256=(Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash }
}
$ready = @($files | Where-Object { -not $_.present -or $_.bytes -eq 0 }).Count -eq 0
[pscustomobject]@{ game=$Game; root=$root; requiredFiles=$files; filesPresent=$ready; runtimeVerified=$false } | ConvertTo-Json -Depth 5
if (-not $ready) { exit 1 }
