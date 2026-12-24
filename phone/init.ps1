# Initialize the local runtime without changing PATH or contacting a phone.
$ErrorActionPreference = "Stop"
$homeDir = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $HOME ".codex" }
$runtime = if ($env:PHONE_RUNTIME) { $env:PHONE_RUNTIME } else { Join-Path $homeDir "phone-mcp-runtime" }
$runtime = [IO.Path]::GetFullPath($runtime)
$env:PHONE_RUNTIME = $runtime
$entry = Join-Path $PSScriptRoot "scripts/init.py"
$venv = Join-Path $runtime "env/Scripts/python.exe"
$probe = "import sys, venv, ensurepip; sys.exit(0 if sys.version_info >= (3,10) else 1)"
foreach ($name in @($venv,"python","python3","py")) {
    $app = Get-Command -Name $name -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if (!$app -or $app.Source -like "*WindowsApps\python*.exe") { continue }
    & $app.Source -I -c $probe
    if ($LASTEXITCODE -eq 0) {
        & $app.Source -B -X utf8 $entry @args
        exit $LASTEXITCODE
    }
}
# No suitable interpreter. Bootstrap an isolated CPython using a verified uv.
if (Test-Path -LiteralPath (Join-Path $runtime "env")) { throw "Existing env is unusable. Set PHONE_RUNTIME to an empty directory." }
switch ($env:PROCESSOR_ARCHITECTURE) {
    "AMD64" { $arch="x86_64"; $sha="4599e5fcab7f4eb1c1524c2ead0a95f825971b5d32015cdc22477193b4b7e27f" }
    "ARM64" { $arch="aarch64"; $sha="8499027486706f43a068b484e8ff22cc2eafe84d9207da46de848832544ff404" }
    default { throw "Install Python 3.10+ for this architecture." }
}
$tmp = Join-Path $runtime ([guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $tmp -Force | Out-Null
$zip = Join-Path $tmp "uv.zip"
Invoke-WebRequest -UseBasicParsing -Uri "https://github.com/astral-sh/uv/releases/download/0.14.0/uv-$arch-pc-windows-msvc.zip" -OutFile $zip
if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ne $sha) { throw "uv SHA-256 mismatch" }
Expand-Archive -LiteralPath $zip -DestinationPath $tmp
$env:UV_PYTHON_INSTALL_DIR = Join-Path $runtime "python"
$env:UV_CACHE_DIR = Join-Path $runtime "uv-cache"
& (Join-Path $tmp "uv.exe") venv --no-config --managed-python --python 3.12 --seed (Join-Path $runtime "env")
if ($LASTEXITCODE -ne 0) { throw "Could not create the Python environment" }
& $venv -B -X utf8 $entry @args
exit $LASTEXITCODE
