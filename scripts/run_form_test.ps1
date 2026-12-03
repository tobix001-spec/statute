# Day 9: run the pre-registered 63-question form test (docs/EXPERIMENT_QLORA.md) for one model.
#   .\scripts\run_form_test.ps1 -Model qwen2.5:7b      -Tag base_rerun
#   .\scripts\run_form_test.ps1 -Model statute-form-v1 -Tag ft_v1
#   .\scripts\run_form_test.ps1 -Model qwen2.5-7b-awq  -Tag vllm_awq -Backend vllm   (Day 10; vLLM on :8100)
param([Parameter(Mandatory)][string]$Model, [Parameter(Mandatory)][string]$Tag, [string]$Backend = "ollama")
$py = "C:\Users\himal\.venvs\statute-win\Scripts\python.exe"
$env:STATUTE_BACKEND = $Backend
$env:STATUTE_MODEL = $Model
$env:RUN_TAG = $Tag
& $py -W ignore evals\day7_handcheck.py            # Day 7 dev 20
& $py -W ignore evals\day7_handcheck.py --fresh    # Day 7 fresh 20
& $py -W ignore evals\run_curated.py               # curated 23
"`n=== form metrics: $Model ($Tag) ==="
& $py -W ignore evals\form_metrics.py "evals\answers\day7_pipeline_$Tag.jsonl" `
    "evals\answers\day7_fresh_pipeline_$Tag.jsonl" "evals\answers\curated_v1_$Tag.jsonl"
Remove-Item Env:STATUTE_MODEL, Env:RUN_TAG, Env:STATUTE_BACKEND
