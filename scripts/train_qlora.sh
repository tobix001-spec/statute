#!/usr/bin/env bash
# Run QLoRA training inside WSL2 (PyTorch training runs in WSL only). From Windows PowerShell:
#   wsl bash /mnt/c/Users/himal/OneDrive/Desktop/Project/scripts/train_qlora.sh
# Smoke test (2 steps):  wsl env MAX_STEPS=2 bash /mnt/c/.../scripts/train_qlora.sh
# Free the GPU first: `ollama stop qwen2.5:7b` in PowerShell (Ollama holds ~5 GB while a model is loaded).
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
mkdir -p "$HOME/statute-artifacts"
export HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
"$HOME/.venvs/statute/bin/python" -W ignore scripts/train_qlora.py 2>&1 | tee "$HOME/statute-artifacts/train_${MAX_STEPS:-full}.log"
