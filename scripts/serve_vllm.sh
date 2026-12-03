#!/usr/bin/env bash
# Day 10: serve Qwen2.5-7B-Instruct-AWQ with vLLM's OpenAI-compatible server on localhost:8100. Run in WSL2:
# (Not 8000: on this machine TCP connects to 127.0.0.1:8000 never complete, from WSL or Windows, even with nothing
#  else listening — a test server on 8100 answers both ways. Cause not found; tested 2026-12-03.)
#   wsl bash /mnt/c/Users/himal/OneDrive/Desktop/Project/scripts/serve_vllm.sh
# Full pipeline runs (retriever's embedder + reranker also on the GPU): GPU_UTIL=0.6 leaves them room:
#   wsl env GPU_UTIL=0.6 bash /mnt/c/.../scripts/serve_vllm.sh
# Stop Ollama's model first (`ollama stop qwen2.5:7b`): both cannot hold the 12 GB GPU at once. Ctrl+C stops vLLM.
set -euo pipefail
export HF_HUB_OFFLINE=1                           # model already downloaded by setup_vllm.sh
exec "$HOME/.venvs/vllm/bin/vllm" serve Qwen/Qwen2.5-7B-Instruct-AWQ \
  --served-model-name qwen2.5-7b-awq \
  --host 127.0.0.1 --port 8100 \
  --max-model-len 8192 \
  --gpu-memory-utilization "${GPU_UTIL:-0.75}" \
  --generation-config vllm
