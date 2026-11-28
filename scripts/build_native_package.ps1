$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $root
$pin = '47993ec6540a09453f6d53fded6c1eec91dcf3eb'
$actual = git -C external-nifly rev-parse HEAD
if ($LASTEXITCODE -ne 0 -or $actual -ne $pin) { throw 'Pinned nifly checkout required' }
cmake -S native/nifbridge -B build/nifbridge -A x64 "-DNIFLY_SOURCE=$root/external-nifly"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
cmake --build build/nifbridge --config Release --parallel 2
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$stage = Join-Path $root 'native-package'
if (Test-Path $stage) { throw 'Native package staging directory already exists' }
New-Item -ItemType Directory -Path "$stage/source" | Out-Null
Copy-Item build/nifbridge/Release/chimster-nifbridge.exe $stage/
Copy-Item native/nifbridge "$stage/source/chimster-nifbridge" -Recurse
git -C external-nifly archive --format=zip --prefix=nifly/ --output="$stage/source/nifly-source.zip" HEAD
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Copy-Item external-nifly/LICENSE "$stage/GPL-3.0.txt"
@("Chimster native NIF helper: GPL-3.0-only", "Upstream: https://github.com/ousnius/nifly", "Upstream revision: $pin", "Source and build instructions: source/chimster-nifbridge/README.md", "Preserve corresponding source and third-party notices.") | Set-Content "$stage/SOURCE-NOTICE.txt" -Encoding utf8
(Get-FileHash "$stage/chimster-nifbridge.exe" -Algorithm SHA256).Hash.ToLowerInvariant() | Set-Content "$stage/SHA256.txt" -Encoding ascii
