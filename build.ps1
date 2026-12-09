# Planning Progress - build a single-file Windows .exe with PyInstaller.
#   .\build.ps1                   build dist\PlanningProgress.exe
#   .\build.ps1 -Package          build, then make dist\PlanningProgress_<yyyy-MM-dd>\ and its .zip
#   .\build.ps1 -Package -Force   same, overwrite an existing exe / package folder / zip without asking
#   .\build.ps1 -Package -NoBuild package the existing dist\PlanningProgress.exe without rebuilding
# Needs: %USERPROFILE%\.venvs\uat-tracker with the app's packages + the pinned PyInstaller:
#   & $py -m pip install -r requirements-build.txt
# This script never installs anything; it only warns when the installed PyInstaller differs from the pin.
# Native tools (python, PyInstaller) log to stderr, so exit codes are checked by hand instead of
# $ErrorActionPreference = "Stop" (which turns stderr lines into errors on Windows PowerShell 5.1).
param(
    [switch]$Package,
    [switch]$Force,
    [switch]$NoBuild
)

$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$py = Join-Path $env:USERPROFILE ".venvs\uat-tracker\Scripts\python.exe"
$name = "PlanningProgress"
$dist = Join-Path $here "dist"
$exe = Join-Path $dist "$name.exe"
$work = Join-Path $env:TEMP "$name-build"          # --workpath / --specpath: outside the project
$buildReq = Join-Path $here "requirements-build.txt"

function Stop-Build([string]$msg) { Write-Host $msg -ForegroundColor Red; exit 1 }

function Confirm-Overwrite([string]$path) {
    if (-not (Test-Path $path) -or $Force) { return }
    $a = Read-Host "$path already exists. Overwrite? (y/N)"
    if ($a -notin @("y", "Y")) { Stop-Build "Stopped - nothing overwritten." }
}

# Pinned PyInstaller version from requirements-build.txt ("pyinstaller==X.Y.Z"), or $null.
function Get-PinnedPyInstaller {
    if (-not (Test-Path $buildReq)) { return $null }
    foreach ($line in Get-Content $buildReq) {
        if ($line -match '^\s*pyinstaller\s*==\s*([^\s#;]+)') { return $Matches[1] }
    }
    return $null
}

if (-not (Test-Path $py)) { Stop-Build "Python environment not found: $py" }
& $py -c "import PyInstaller" 2>$null
if ($LASTEXITCODE -ne 0) { Stop-Build "PyInstaller missing: & `"$py`" -m pip install -r `"$buildReq`"" }
$pinned = Get-PinnedPyInstaller
if ($pinned) {
    $installed = (& $py -c "import PyInstaller; print(PyInstaller.__version__)" 2>$null | Out-String).Trim()
    if ($installed -ne $pinned) {
        Write-Host "Warning: PyInstaller $installed installed, requirements-build.txt pins $pinned" -ForegroundColor Yellow
    }
}

if ($NoBuild) {
    if (-not (Test-Path $exe)) { Stop-Build "-NoBuild: $exe not found" }
}
else {
    Confirm-Overwrite $exe

    # --collect-submodules: packages that import modules at runtime, which PyInstaller's static scan can miss
    #   uat_tracker  the app itself: CLI commands import ui / services inside functions
    #   watchdog     picks its file observer per OS at runtime (read_directory_changes / winapi on Windows)
    #   anthropic    weekly AI report: lazily loaded resource / type modules
    #   win32com     Excel and Outlook automation via COM (client, gen_py support)
    # --collect-data uat_tracker: migrations\*.sql, migrations_app\*.sql, resources\project_template.json
    #   (read with importlib.resources, so they must be inside the exe)
    $pyiArgs = @(
        "-m", "PyInstaller",
        "--noconfirm", "--clean", "--onefile", "--noconsole",
        "--name", $name,
        "--paths", (Join-Path $here "src"),
        "--distpath", $dist,
        "--workpath", (Join-Path $work "work"),
        "--specpath", $work,
        "--collect-submodules", "uat_tracker",
        "--collect-submodules", "watchdog",
        "--collect-submodules", "anthropic",
        "--collect-submodules", "win32com",
        "--collect-data", "uat_tracker",
        (Join-Path $here "packaging\planning_progress.py")
    )
    Push-Location $here
    & $py @pyiArgs
    $rc = $LASTEXITCODE
    Pop-Location
    if ($rc -ne 0) { Stop-Build "PyInstaller failed (exit $rc)" }
}
$size = [math]::Round((Get-Item $exe).Length / 1MB, 1)
Write-Host "Exe: $exe ($size MB)" -ForegroundColor Green

if (-not $Package) { exit 0 }

# ---- distribution folder + zip: only the exe, config.toml (from config.example.toml) and the read-me
$stamp = Get-Date -Format "yyyy-MM-dd"
$pkg = Join-Path $dist "${name}_$stamp"
$zip = "$pkg.zip"
# The read-me is the only .txt in packaging\ (its name is Thai; this file stays ASCII, so no name here).
$readmes = @(Get-ChildItem (Join-Path $here "packaging") -Filter "*.txt" -File)
if ($readmes.Count -ne 1) {
    $found = ($readmes | ForEach-Object { $_.Name }) -join ", "
    Stop-Build "Expected exactly one read-me .txt in packaging\, found $($readmes.Count): $found"
}
$readme = $readmes[0]

Confirm-Overwrite $pkg
Confirm-Overwrite $zip
try {
    if (Test-Path $pkg) { Remove-Item $pkg -Recurse -Force -ErrorAction Stop }
    if (Test-Path $zip) { Remove-Item $zip -Force -ErrorAction Stop }
    New-Item -ItemType Directory $pkg -ErrorAction Stop | Out-Null
    Copy-Item $exe $pkg -ErrorAction Stop
    Copy-Item (Join-Path $here "config.example.toml") (Join-Path $pkg "config.toml") -ErrorAction Stop
    Copy-Item $readme.FullName $pkg -ErrorAction Stop
}
catch { Stop-Build "Packaging failed: $_" }

# Zip (Python zipfile: keeps the Thai read-me name), list it, and compare the exe hash in the zip with dist\
Write-Host "Zip: $zip"
& $py (Join-Path $here "packaging\make_zip.py") $pkg $zip $exe
if ($LASTEXITCODE -ne 0) { Stop-Build "Zip failed or HASH MISMATCH" }
Write-Host "Hash OK" -ForegroundColor Green
