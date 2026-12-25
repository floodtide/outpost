# Bootstrap OUTPOST on Windows. Does not format drives or invent missing mounts.
$ErrorActionPreference = "Stop"

$platform = "windows-x64"
Write-Host "OUTPOST bootstrap on $platform"

function Find-OutpostRoot {
    if ($env:OUTPOST_ROOT -and (Test-Path $env:OUTPOST_ROOT)) {
        return $env:OUTPOST_ROOT
    }
    foreach ($letter in 68..90) {
        $root = "{0}:\OUTPOST" -f [char]$letter
        if (Test-Path $root) { return $root }
    }
    $here = Split-Path -Parent $PSScriptRoot
    if (Test-Path (Join-Path $here "outpost.py")) { return $here }
    throw "No OUTPOST drive or project root found."
}

$outpostHome = Find-OutpostRoot
Write-Host "Using $outpostHome"

$python = $null
if (Get-Command python -ErrorAction SilentlyContinue) {
    $python = "python"
} elseif (Get-Command python3 -ErrorAction SilentlyContinue) {
    $python = "python3"
} else {
    $archive = Get-ChildItem (Join-Path $outpostHome "runtimes\python") -Filter "*windows-msvc-install_only.tar.gz" -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $archive) {
        throw "Python is not installed and no portable Windows Python archive was found."
    }
    $work = Join-Path $env:USERPROFILE ".outpost\work\python-extract"
    New-Item -ItemType Directory -Force -Path $work | Out-Null
    tar -xzf $archive.FullName -C $work
    $found = Get-ChildItem $work -Recurse -Filter python.exe | Select-Object -First 1
    if (-not $found) { throw "Extracted archive did not contain python.exe" }
    $python = $found.FullName
}

$cli = Join-Path $outpostHome "project\outpost.py"
if (-not (Test-Path $cli)) { $cli = Join-Path $outpostHome "outpost.py" }
if (-not (Test-Path $cli)) { throw "outpost.py not found" }

if ($args.Count -eq 0) {
    & $python $cli doctor
} else {
    & $python $cli @args
}
