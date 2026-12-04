# Day 15: serve Qwen3.6-35B-A3B with colibrì (Windows CUDA build) on port 8101, detached, for the experiment in
# docs/EXPERIMENT_QWEN36_COLIBRI.md. Engine and model live outside OneDrive. Stop vLLM first (GPU is shared).
#   .\scripts\serve_colibri.ps1            # start;   log: C:\Users\himal\Models\colibri_serve.log
param([string]$Engine = "C:\Users\himal\tools\colibri\v2.3.0",
      [string]$ModelDir = "C:\Users\himal\Models\qwen36_i4_gs64",
      [int]$Port = 8101, [int]$Ctx = 8192,
      [int]$VramGB = 9)   # expert tier on the GPU; leaves ~3 GB for the retriever's embedder + reranker
# Without --gpu colibrì stays on the CPU even with the CUDA build (seen 2026-12-04: 0 MiB VRAM used).
$py = "C:\Users\himal\.venvs\statute-win\Scripts\python.exe"
$log = "C:\Users\himal\Models\colibri_serve.log"
$args_ = "`"$Engine\coli`" serve --model `"$ModelDir`" --model-id qwen36-35b --host 127.0.0.1 --port $Port --ctx $Ctx --no-think --gpu 0 --vram $VramGB"
$p = Start-Process $py -ArgumentList $args_ -WorkingDirectory $Engine -WindowStyle Hidden -PassThru `
    -RedirectStandardOutput $log -RedirectStandardError "$log.err"
"colibri starting, pid $($p.Id), http://127.0.0.1:$Port/v1  (log $log)"
