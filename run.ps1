# AgentShield — Windows launcher (PowerShell)
# Usage:  .\run.ps1 run      (or: setup | data | llm | eval | test)
# If PowerShell blocks scripts, run:
#   powershell -ExecutionPolicy Bypass -File .\run.ps1 run

param(
  [Parameter(Position = 0)]
  [ValidateSet("setup", "data", "run", "llm", "eval", "test", "reset", "help")]
  [string]$Task = "run"
)

$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

# make's equivalent: the app imports from backend/
$env:PYTHONPATH = "backend"

# prefer the py launcher, fall back to python
if (Get-Command py -ErrorAction SilentlyContinue) { $py = "py" } else { $py = "python" }

function Invoke-Data {
  Write-Host "generating the synthetic world (seed 20261208)..." -ForegroundColor Cyan
  & $py "data\generator\generate.py"
  & $py "data\generator\stress.py"
}

function Invoke-Server([string]$mode) {
  if (-not (Test-Path "data\corpus\manifest.json")) { Invoke-Data }
  if ($mode -eq "llm") {
    $env:AGENTSHIELD_PLANNER = "llm"
    if (-not $env:GROQ_API_KEY -and -not $env:GEMINI_API_KEY -and -not $env:OPENAI_API_KEY) {
      Write-Host "No API key set - falling back to replay." -ForegroundColor Yellow
      Write-Host '  $env:GROQ_API_KEY="gsk_..."' -ForegroundColor DarkGray
    }
  }
  Write-Host ""
  Write-Host "  AgentShield console ->  http://127.0.0.1:8000" -ForegroundColor Green
  Write-Host "  press Ctrl+C to stop" -ForegroundColor DarkGray
  Write-Host ""
  & $py -m uvicorn agentshield.api.app:app --host 127.0.0.1 --port 8000
}

switch ($Task) {
  "setup" {
    Write-Host "installing dependencies..." -ForegroundColor Cyan
    & $py -m pip install -r requirements.txt
    Invoke-Data
  }
  "data" { Invoke-Data }
  "run"  { Invoke-Server "replay" }
  "llm"  { Invoke-Server "llm" }
  "eval" { & $py -m agentshield.cli eval }
  "test" { & $py -m pytest -q }
  "reset" {
    # `eval` republishes this machine's latency into results.json; `data` regenerates the
    # world. Neither should leave the tree dirty when you go to submit.
    Write-Host "restoring generated files under data\ ..." -ForegroundColor Cyan
    git checkout -- data/corpus/results.json data/zones
    git status --short -- data
    Write-Host "done. Anything still listed above is a real change, not a regenerated file." -ForegroundColor DarkGray
  }
  default {
    Write-Host "usage: .\run.ps1 [setup|data|run|llm|eval|test|reset]"
  }
}
