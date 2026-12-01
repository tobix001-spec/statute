# Progress

## Day 1 — 2026-11-30 / 12-01 — Setup
Done:
- Windows: nvidia-smi OK (RTX 5070, KMD 621.24, CUDA UMD 13.5, 12227 MiB); Git 2.55.0
- Ollama 0.40.18 installed (qwen2.5:7b, qwen2.5:3b pulled) — GPU check pending
- WSL2 enabled; Ubuntu 24.04.5; nvidia-smi inside WSL OK; Python 3.12.3
- ~/statute scaffolded; first commit
Broke / fixed:
- WSL2 "Virtual Machine Platform" was off -> wsl --install --no-distribution + reboot
Next: ollama ps 100% GPU; venv + CUDA PyTorch; Docker Desktop + pgvector
Open questions: Antigravity WSL remote support (verify against its docs)
