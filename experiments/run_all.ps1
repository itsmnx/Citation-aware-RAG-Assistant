# Runs every remaining experiment in order and logs each one.
# From the project-code folder:   powershell -ExecutionPolicy Bypass -File experiments\run_all.ps1
# Total time on a laptop CPU: roughly 3 to 4 hours. Keep the laptop plugged in and awake.
# Each step's output is saved in experiments\results\logs\. A failed step does not stop the others.

$ErrorActionPreference = "Continue"
$py = Join-Path $PSScriptRoot "venv\Scripts\python.exe"
if (-not (Test-Path $py)) { Write-Host "Experiment environment not found: $py"; exit 1 }
$logs = Join-Path $PSScriptRoot "results\logs"
New-Item -ItemType Directory -Force -Path $logs | Out-Null
$env:PYTHONUNBUFFERED = "1"
$env:TQDM_DISABLE = "1"                      # no progress bars in the logs
$env:HF_HUB_DISABLE_SYMLINKS_WARNING = "1"
$env:PYTHONWARNINGS = "ignore"

function Step($name, [string[]]$arguments) {
    $log = Join-Path $logs "$name.txt"
    Write-Host "`n==== $(Get-Date -Format 'HH:mm')  $name  (log: $log)" -ForegroundColor Cyan
    & $py @arguments 2>&1 | Tee-Object -FilePath $log
    if ($LASTEXITCODE -ne 0) { Write-Host "!!!! $name failed (exit $LASTEXITCODE); continuing" -ForegroundColor Yellow }
}

$e = $PSScriptRoot
Step "00_install"            @("-m", "pip", "install", "-q", "-r", "$e\requirements.txt")
Step "00_install_optional"   @("-m", "pip", "install", "-q", "sentencepiece", "protobuf")
Step "01_tests"              @("-m", "pytest", "-q", $e)
Step "02_E5b_nfcorpus"       @("$e\adaptive_retrieval.py", "--dataset", "nfcorpus")
Step "03_E3_verifier"        @("$e\verify_claims.py")
Step "04_E2_rerank_scifact"  @("$e\rerank_experiment.py")
Step "05_E2_rerank_nfcorpus" @("$e\rerank_experiment.py", "--dataset", "nfcorpus")
Step "06_E1b_bge_scifact"    @("$e\retrieval_baselines.py", "--model", "BAAI/bge-small-en-v1.5")
Step "07_E1b_bge_nfcorpus"   @("$e\retrieval_baselines.py", "--model", "BAAI/bge-small-en-v1.5", "--dataset", "nfcorpus")
Step "08_E1b_mpnet_scifact"  @("$e\retrieval_baselines.py", "--model", "sentence-transformers/all-mpnet-base-v2")
Step "09_E1b_mpnet_nfcorpus" @("$e\retrieval_baselines.py", "--model", "sentence-transformers/all-mpnet-base-v2", "--dataset", "nfcorpus")
Step "10_E1b_specter_scifact" @("$e\retrieval_baselines.py", "--model", "sentence-transformers/allenai-specter")
Step "11_E2_bge_reranker_scifact" @("$e\rerank_experiment.py", "--reranker", "BAAI/bge-reranker-base")
Step "12_collect"            @("$e\collect_results.py")

Write-Host "`nAll steps finished at $(Get-Date -Format 'HH:mm'). Send experiments\results\ALL_RESULTS.md" -ForegroundColor Green
