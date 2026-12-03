#!/usr/bin/env bash
# Day 10: separate WSL2 venv for vLLM (it pins its own torch; Statute's venv keeps torch 2.15). Run inside WSL2:
#   wsl bash /mnt/c/Users/himal/OneDrive/Desktop/Project/scripts/setup_vllm.sh
# Safe to re-run. Venv ~/.venvs/vllm and model cache ~/.cache/huggingface stay in Linux, never in OneDrive.
set -euo pipefail
export PATH="$HOME/.local/bin:$PATH"
VENV="$HOME/.venvs/vllm"
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VLLM_VERSION=0.34.0                              # pinned: newest on PyPI on 2026-12-03 (needs torch 2.14.0)
MODEL=Qwen/Qwen2.5-7B-Instruct-AWQ              # official 4-bit AWQ build of the same model (~5.6 GB); Apache-2.0

[ -x "$VENV/bin/python" ] || uv venv --python 3.12 "$VENV"
uv pip install --python "$VENV/bin/python" "vllm==$VLLM_VERSION"
uv pip freeze --python "$VENV/bin/python" > "$REPO/env/vllm-requirements.txt"   # exact versions, for the record

"$VENV/bin/python" - <<EOF
import torch, vllm
print("vllm", vllm.__version__, "| torch", torch.__version__, "| CUDA", torch.version.cuda,
      "| GPU", torch.cuda.get_device_name(0), "| sm", torch.cuda.get_device_capability(0),
      "| arch list has sm_120:", "sm_120" in torch.cuda.get_arch_list())
from huggingface_hub import snapshot_download
print("model at", snapshot_download("$MODEL"))
EOF
