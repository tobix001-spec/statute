# Progress

## Day 1 — 2026-11-30 / 12-01 — Setup — GATE PASSED
Gate evidence:
- Windows nvidia-smi: RTX 5070, KMD 621.24, CUDA UMD 13.5, 12227 MiB (~1.5 GB used by display)
- WSL2 nvidia-smi: same GPU visible in Ubuntu 24.04.5
- ollama ps: qwen2.5:7b 4.8 GB, 100% GPU, ctx 4096 (Ollama 0.40.18 on Windows)
- torch 2.15.0+cu132, torch.cuda.is_available() True, capability (12,0), GPU matmul OK
- Docker 29.10.1 / Compose v5.8.1; pgvector/pgvector:pg17; CREATE EXTENSION vector -> 0.8.7
- First commit 426be84
Environment: uv 0.13.10; DB on 127.0.0.1:5432, creds in .env (gitignored)
Moved (2026-12-01, user's choice): repo now in C:\Users\himal\OneDrive\Desktop\Project.
- venv recreated at ~/.venvs/statute (torch 2.15.0+cu132, cuda True, numpy 2.5.4)
- compose pinned `name: statute` -> same volume statute_statute_pgdata; vector 0.8.7 confirmed
- git: use Windows git here (WSL git fails chmod on /mnt/c); fsck OK
- old copy ~/statute kept until user confirms deletion
Broke / fixed:
- WSL2 "Virtual Machine Platform" off -> wsl --install --no-distribution + reboot
- PowerShell->wsl quoting mangled git config -> run commands from .sh files
Next (Day 2): SPEC.md; tokens/context/sampling; choose 7-8B model; legislation.gov.uk /data.xml fetcher; ingest 3 Acts
Open questions: Antigravity WSL remote support; Ollama update 0.40.19 available
