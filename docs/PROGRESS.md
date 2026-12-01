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
## Day 2 — 2026-12-01 — Spec + ingest (block 1)
Done:
- SPEC.md v0.1 drafted (awaiting user review)
- src/statute/fetch.py: whole-Act /data.xml -> data/raw/<act>/<dct:valid>.xml + .json sidecar (url, sha256, licence)
- src/statute/clml.py: CLML -> provisions JSONL (stable ID, citation, title, heading path, text, url,
  version_url, version_date, extent, status, unapplied-effects flag)
- 3 Acts: CRA 2015 c.15 (434, v2026-10-29), EqA 2010 c.15 (561, v2026-10-30), ERA 1996 c.18 (527, v2026-10-30)
  = 1522 provisions, 1522 unique IDs, 0 missing version_date/url
- tests: 8 passing (fixtures: CRA s.9, ERA s.43K)
- spot-check: 10 random provisions, pinned version_url HTTP 200, text identical to per-provision feed
Broke / fixed:
- editable pip install fails on /mnt/c (chmod) -> .pth file in ~/.venvs/statute pointing at src/
- per-provision DocumentURI carries a /YYYY-MM-DD suffix -> stable_id() strips it
- literal newlines inside CLML text -> whitespace collapsed; only block elements start lines
- table cells ran together -> " | " separators
- CRA NumberOfProvisions 472 vs 434 parsed: the 38 extra P1s are BlockAmendment text quoted into other Acts (correctly excluded)
Known limits: "orLocal Health Board" (ERA s.43K) — adjacent amendment elements with no space in source; spot-check uses the same parser both sides (consistency, not independent truth)

## Day 2 — block 2 — Full environment
- pyproject.toml declares every 14-day dependency (core + retrieval/eval/finetune/dev groups); uv.lock pins 141 packages
- scripts/setup_wsl.sh = one-command rebuild (uv sync -> ~/.venvs/statute, .pth link, .env, db up, verify)
- scripts/verify_env.py: python, imports, torch+CUDA, bitsandbytes 4-bit on GPU, pgvector, ollama, tests -> 7/7 OK
- Broke/fixed: WSL could not reach Windows Ollama (127.0.0.1 only, WSL NAT) -> ~/.wslconfig networkingMode=mirrored + wsl --shutdown
- DB container now restart: unless-stopped
- Deferred: vLLM gets its own env on Day 10 (pins its own torch)

Next: gate items — user explains tokens/context/sampling; user reviews SPEC.md; model choice

Day 2 plan (original): SPEC.md; tokens/context/sampling; choose 7-8B model; legislation.gov.uk /data.xml fetcher; ingest 3 Acts
Open questions: Antigravity WSL remote support; Ollama update 0.40.19 available
