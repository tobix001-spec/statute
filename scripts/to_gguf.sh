#!/usr/bin/env bash
# Day 9: merged Safetensors -> GGUF bf16 -> GGUF Q4_K_M (same quantisation as the qwen2.5:7b baseline). Run in WSL2:
#   wsl bash /mnt/c/Users/himal/OneDrive/Desktop/Project/scripts/to_gguf.sh
# Needs cmake once:  wsl -u root bash -c "apt-get install -y cmake"
# llama.cpp lives in ~/tools (outside OneDrive) with its own venv, so the project's uv.lock is untouched.
set -euo pipefail
LC="$HOME/tools/llama.cpp"
ART=/mnt/c/Users/himal/statute-artifacts
MERGED="$ART/qlora_form_v1_merged"
BF16="$ART/statute-form-v1-bf16.gguf"
Q4="$ART/statute-form-v1-Q4_K_M.gguf"

[ -d "$LC" ] || git clone --depth 1 https://github.com/ggml-org/llama.cpp "$LC"
echo "llama.cpp commit: $(git -C "$LC" rev-parse --short HEAD)"

if [ ! -x "$HOME/.venvs/llamacpp/bin/python" ]; then
  "$HOME/.local/bin/uv" venv --python 3.12 "$HOME/.venvs/llamacpp"
  "$HOME/.local/bin/uv" pip install --python "$HOME/.venvs/llamacpp/bin/python" \
      -r "$LC/requirements/requirements-convert_hf_to_gguf.txt"
fi

[ -f "$BF16" ] || "$HOME/.venvs/llamacpp/bin/python" "$LC/convert_hf_to_gguf.py" "$MERGED" --outtype bf16 --outfile "$BF16"

if [ ! -x "$LC/build/bin/llama-quantize" ]; then
  cmake -S "$LC" -B "$LC/build" -DGGML_CUDA=OFF -DLLAMA_CURL=OFF -DCMAKE_BUILD_TYPE=Release
  cmake --build "$LC/build" --target llama-quantize -j "$(nproc)"
fi
"$LC/build/bin/llama-quantize" "$BF16" "$Q4" Q4_K_M
ls -lh "$Q4"
