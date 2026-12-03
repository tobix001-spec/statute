# Statute — architecture (Day 11, 2026-12-03)

Follows the layered build-up in Huyen, *AI Engineering*, Ch. 10: context construction → guardrails → model gateway →
(cache) → observability. Every box is one module in `src/statute/`.

```
 Browser (static/index.html)        Terminal (cli.py)
          │  POST /api/ask                  │
          ▼                                 ▼
 web.py  FastAPI on 127.0.0.1:8200 ── input guardrail: 3–1000 chars (Pydantic, HTTP 422)
          │  one request at a time (LOCK)
          ▼
 pipeline.ask_statute ──────────────────────────────────────────────────────────────┐
   1. guard.neutralise(question)        input guardrail: injection sentences removed │
   2. retrieve.Retriever.search         BM25 (bm25s) + dense (bge-small, pgvector)    │  timings:
                                        → RRF → bge-reranker-base, top 16            │  retrieve_s
   3. select_passages + quality.classify  drop not-law / repealed / duplicate → 8     │
   4. guard.neutralise(passages)        indirect-injection guardrail                 │
   5. answer.answer → prompting.ask     prompt v1 (src/prompts/) → MODEL GATEWAY      │  answer_s
        check → one repair → strip      STATUTE_BACKEND: vllm (default) | ollama      │
   6. verify.check_source               live legislation.gov.uk text + version date   │  verify_s
                                        (cache ~/.cache/statute/source_checks.json)  │
   7. support filter + drop_bad_labels  output guardrails: cited text must support    │
   8. format_citation, disclaimer       Act, year, section, version date, URL         │
 ◄───────────────────────────────────────────────────────────────────────────────────┘
          │
          ▼
 logs.log_request → ~/statute-artifacts/logs/requests-YYYY-MM-DD.jsonl   (observability)
```

| Component | Where it runs | Notes |
|---|---|---|
| Web server, CLI, pipeline, retriever | Windows venv `~/.venvs/statute-win` | embedder + reranker on the GPU via CUDA |
| Postgres + pgvector | Docker, 127.0.0.1:5432 | 124,796 passages; HNSW cosine index |
| Generator (default) | vLLM 0.34.0 in WSL2, 127.0.0.1:8100 | Qwen2.5-7B-Instruct-AWQ, GPU_UTIL=0.6 (evals/SERVING.md) |
| Generator (fallback) | Ollama on Windows, :11434 | qwen2.5:7b Q4_K_M |
| Source checks | legislation.gov.uk over HTTPS | only external call; retried once, never cached on failure |

**Data that never becomes instructions:** the question, retrieved passages and fetched legislation are all passed
through `guard.neutralise` and placed in the prompt as labelled data (`<passages>`, `[P#]`).

**What each log record lets us answer later:** which code and settings (commit, backend, model, prompt version,
K/POOL), what was retrieved and cited (chunk ids, live statuses), which guardrails fired (injection, repair, strip,
unsupported), and where the time went (retrieve / answer / verify).

**Known limits:** one request at a time (shared DB connection and GPU models); local only (127.0.0.1); no
authentication; logs hold the raw questions and stay on this PC.
