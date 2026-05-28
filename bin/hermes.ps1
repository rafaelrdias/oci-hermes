$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoDir = if ($env:HERMES_REPO_DIR) { $env:HERMES_REPO_DIR } else { Resolve-Path (Join-Path $ScriptDir "..") }
$env:PYTHONPATH = "$RepoDir$([IO.Path]::PathSeparator)$env:PYTHONPATH"
$VenvPython = Join-Path $RepoDir ".venv\Scripts\python.exe"
if (Test-Path $VenvPython) {
    & $VenvPython -m hermes @args
} else {
    python -m hermes @args
}
exit $LASTEXITCODE
