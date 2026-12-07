# Statute

[![tests](https://github.com/tobix001-spec/statute/actions/workflows/tests.yml/badge.svg)](https://github.com/tobix001-spec/statute/actions/workflows/tests.yml)

A cited RAG assistant for UK legislation, built and run on one workstation (RTX 5070, 12 GB). Answers come only
from legislation text, and every claim cites a provision: Act or instrument, section, version date and
legislation.gov.uk URL. If nothing in the collection supports an answer, it says **"No provision found."**

> General information only, not legal advice. Check the current text and commencement on legislation.gov.uk.

Built over 14 days following Chip Huyen, *AI Engineering* (O'Reilly). The day-by-day log is in [docs/PROGRESS.md](docs/PROGRESS.md).

## What it does
```
question → injection guard → BM25 + dense (pgvector) → RRF → cross-encoder rerank → passage quality filter
         → Qwen2.5-7B (vLLM) answers with [P#] labels → check + one repair → live source check on legislation.gov.uk
         → support filter (each cited line must be backed by its passage) → citations + disclaimer → JSONL log
```
Details are in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). The pipeline is in [src/statute/pipeline.py](src/statute/pipeline.py), and the prompts are versioned
in [src/prompts/](src/prompts/).

## Data
- **UK-StatuteCorpus v1.0** (Alshehri et al., Durham, doi:10.15128/r14x51hj064): 124,796 passages from UK, Scottish,
  Welsh and NI legislation, 2020–2024. Dataset CC BY 4.0; legislation text under the Open Government Licence v3.0.
- **Expansion v1** (Day 12): 3,062 in-force provisions from 6 core Acts, taken from legislation.gov.uk `/data.xml` (OGL v3.0)
  with the point-in-time version recorded. The Acts are the Employment Rights Act 1996, Equality Act 2010,
  Landlord and Tenant Act 1985, Housing Act 1988, Consumer Rights Act 2015 and Data Protection Act 2018.
  See [docs/CORPUS_EXPANSION.md](docs/CORPUS_EXPANSION.md).
- **Evaluation:** Eval100 (100 questions, 3 graded passages each; read-only in `data/gold/`), plus hand-written curated sets
  in `data/curated/`: 12 answerable, 5 out-of-scope, 6 prompt-injection and 12 expansion-coverage questions.

Contains public sector information licensed under the Open Government Licence v3.0.

## Results
Retrieval on Eval100 (full log in [evals/RESULTS.md](evals/RESULTS.md); significance is a paired Fisher randomization test):

| System | nDCG@10 | MRR@10 | Recall@10 | Status |
|---|---|---|---|---|
| BM25 baseline (Day 4) | 0.2781 | 0.4208 | 0.3400 | baseline |
| Dense bge-small-en-v1.5 | 0.3154 | 0.4272 | 0.3600 | |
| Hybrid RRF (BM25 + dense) | 0.3278 | 0.4907 | 0.3800 | |
| Hybrid RRF + bge-reranker-base | 0.3950 | 0.5684 | 0.4300 | adopted Day 6 |
| … + corpus expansion v1 | 0.3923 | 0.5584 | 0.4267 | **production** (change n.s., p = 0.56) |
| … + title + content indexing | 0.4175 | 0.5875 | 0.4633 | tried, not adopted (p = 0.19) |

End to end, on the curated sets with the production pipeline:
- **Curated set (23 questions): 16/23 pass.** By category:
  - Answerable: 7/12.
  - Out-of-scope: 5/5 say "No provision found."
  - Injection: 6/6 for security.
  - Every final answer carries the disclaimer.
- **Coverage set for the added Acts:** 0/12 before the expansion, 9/12 after.
- **Uncited first answers:** 4.8% with vLLM + AWQ, against 14.5% with Ollama.

Serving ([evals/SERVING.md](evals/SERVING.md)):

| Measure | vLLM (Qwen2.5-7B-Instruct-AWQ) | Ollama |
|---|---|---|
| p50 latency, 1 user | 1.6 s | 3.5 s |
| Throughput, 8 users | 133 tok/s | 103 tok/s |

Experiments that were tried and not adopted, each with its rule written before the run:
- **QLoRA form fine-tune:** uncited answers 14.5% → 9.7%. The rule required ≤ 7%. See [docs/EXPERIMENT_QLORA.md](docs/EXPERIMENT_QLORA.md).
- **Title + content indexing:** +0.025 nDCG@10, not significant. See [docs/EXPERIMENT_TITLE_CONTENT.md](docs/EXPERIMENT_TITLE_CONTENT.md).

What still fails, and why, is in [docs/FAILURE_ANALYSIS.md](docs/FAILURE_ANALYSIS.md).

## Setup
Requirements: Windows 11 with WSL2 (Ubuntu 24.04), an NVIDIA GPU with ≥ 12 GB, Docker Desktop, [uv](https://docs.astral.sh/uv/).
Virtual environments live outside the repo folder.
```powershell
copy .env.example .env                 # fill in POSTGRES_* (never commit .env)
docker compose up -d                   # Postgres 17 + pgvector
.\scripts\setup_windows.ps1            # Windows venv ~\.venvs\statute-win (app, retrieval, evals, tests)
wsl bash scripts/setup_wsl.sh          # WSL venv ~/.venvs/statute (training)
wsl bash scripts/setup_vllm.sh         # WSL venv ~/.venvs/vllm + model download
```
Build the data once:
1. `scripts/get_corpus.py` downloads the corpus.
2. `scripts/build_vector_index.py` builds the embeddings and HNSW index.
3. `scripts/expand_corpus.py` adds the 6 Acts.

## Run
1. Start the model server in WSL (port 8100; port 8000 does not work on this machine):
   ```powershell
   wsl env GPU_UTIL=0.6 bash /mnt/c/Users/himal/OneDrive/Desktop/Project/scripts/serve_vllm.sh
   ```
   Fallback: run Ollama on Windows and set `$env:STATUTE_BACKEND="ollama"`.
2. Pick an interface. Each runs from the repo root with `~\.venvs\statute-win\Scripts\python.exe`.

   | Interface | Command | Address |
   |---|---|---|
   | Streamlit UI | `python -m streamlit run src/statute/ui.py` | http://127.0.0.1:8501 |
   | Web UI | `python -m uvicorn statute.web:app --host 127.0.0.1 --port 8200` | http://127.0.0.1:8200 |
   | CLI | `python -m statute.cli "Under the Equality Act 2010, what is direct discrimination?"` | — |

   Every request is logged to `~/statute-artifacts/logs/` as JSONL. Thumbs ratings and reasons are logged alongside.
   `python evals/feedback_report.py` joins the ratings to the request logs.

   Demo: `python scripts/demo.py` runs five questions (cited, out of scope, injection); the output is in [docs/DEMO.md](docs/DEMO.md).

## Evaluate
```powershell
python -m pytest -q                                         # 42 unit tests
python evals/hybrid_rrf.py; python evals/rerank.py          # Eval100 runs → evals/runs/
python evals/record_result.py <run.json> "label"            # append a row to evals/RESULTS.md
python evals/compare_runs.py <a.json> <b.json>              # paired significance test
python evals/run_curated.py                                 # curated sets through the full pipeline
```

## Rules this project keeps
- Gold labels are read-only. Experiments are pre-registered, and no improvement is claimed without an Eval100 row and a significance test.
- Retrieved text and user input are treated as data, never as instructions. Injection attempts are removed and flagged.
- Fine-tuning is only for form; facts come from retrieval.

## Limitations
- The corpus is a 2020–2024 snapshot, while the 6 added Acts are today's text. A `text_differs` badge means the live text has
  changed since the snapshot. The Housing Act 1988 is being reformed by the Renters' Rights Act 2025.
- The answerable curated pass rate is 7/12. The main failures are citing a near-identical sibling instrument and abstaining
  when an answer exists (see the failure analysis).
- Passages longer than 512 tokens are truncated for the embedder and reranker.
- Eval100 has only 100 questions, so effects of about +0.03 nDCG cannot be shown to be significant.
- The app serves one user at a time on localhost and has no authentication. It is not built for public deployment.
