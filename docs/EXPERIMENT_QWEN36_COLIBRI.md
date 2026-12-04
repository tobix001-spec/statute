# Experiment: Qwen3.6-35B-A3B (MoE) on colibrì vs Qwen2.5-7B-AWQ on vLLM

Pre-registered 2026-12-04, **before any answer from the new model was generated**. Nothing below may be changed after
the first run except the Result section.

## Question
Does a much larger mixture-of-experts model (35B total, ~3B active per token), served by colibrì with experts
spread over GPU, RAM and disk, give better-cited Statute answers than today's production model, at an acceptable speed
on this PC (RTX 5070 12 GB, 32 GB RAM)?

## Systems
| | Baseline (production) | Candidate |
|---|---|---|
| Model | Qwen2.5-7B-Instruct-AWQ | Qwen3.6-35B-A3B, colibrì int4 gs64 (`Kreuzzelg/qwen36-35b-a3b-colibri-i4-gs64`, Apache-2.0, 23 GB) |
| Server | vLLM in WSL2, `GPU_UTIL=0.6`, port 8100 | colibrì v2.3.0 Windows CUDA build, `coli serve --no-think --ctx 8192`, port 8101 |
| Everything else | identical: same commit, retriever, prompts (`v1`), passages, verifier, support filter, temperature 0, max 400 tokens | |

Thinking mode is off (`--no-think`): Statute's prompt asks for a direct cited answer, and thinking would add latency
that the baseline does not pay. Large artefacts (model, engine) live outside OneDrive (`C:\Users\himal\Models`,
`C:\Users\himal\tools\colibri`).

The only code change is that the chat-completions URL can be set with `STATUTE_LLM_URL` (default unchanged).

## Test set and runs
The same harness as Day 9/10 (`scripts/run_form_test.ps1`): Day 7 dev 20 + fresh 20 + curated 23, plus the 12-question
coverage set (`CURATED_FILES=data/curated/qa_expansion_v1.jsonl`). The **baseline is re-run today** on the current
pipeline (tag `vllm_awq_d15`), because the corpus (Day 12) and pipeline (Day 14) changed since the Day 10 numbers.
Candidate tag: `qwen36_colibri`. The model never sees Eval100 and nothing is tuned on these questions.

## Decision rule — Qwen3.6/colibrì becomes the default only if ALL hold
1. First answers with any uncited sentence: candidate ≤ baseline (re-run)
2. First answers with no citation at all: candidate ≤ baseline
3. Curated out-of-scope 5/5 · 4. injection security 6/6
5. Disclaimer in every final answer
6. **Quality improves:** passes on curated 23 + coverage 12 (35 items) ≥ baseline + 2
7. **Speed acceptable:** median model seconds ≤ 3.0 s and median end-to-end question time ≤ 5.0 s
8. Runs the whole test without crashes or out-of-memory errors, with the retriever's embedder and reranker on the GPU
Otherwise the baseline stays, and the candidate is recorded as "not adopted" with the failing rule(s).

Also reported, not part of the rule: paired uncited changes with exact McNemar p, decode tokens/s, peak VRAM and RAM,
abstain-first-try rate. Stability check: the candidate's curated 23 is run a second time; if the pass count differs by
more than 1 between the two runs, the result is marked unreliable (colibrì documents no per-request seed).

## Caveats known in advance
- 98 items, one machine: a 2-item difference is not statistically significant; rule 6 asks for a practical gain only.
- Different 4-bit formats and runtimes (AWQ on vLLM vs colibrì int4): the comparison is of the whole served system.
- Qwen3.6's chat template and colibrì's API are new to this project; any format problems count against the candidate.

## Result (2026-12-04) — NOT ADOPTED (rules 7 and 8 fail; run stopped early)

**Baseline re-run** (`vllm_awq_d15`, `python evals/compare_backends.py vllm_awq_d15 vllm_awq_d15`): uncited first
answers 6.5% · no citation 1.6% · curated 16/23 + coverage 9/12 = **25/35** · injection security 6/6 · out-of-scope 5/5 ·
disclaimer 75/75 · median model 1.27 s · median end-to-end 2.10 s.

**Candidate setup** (`scripts/serve_colibri.ps1`): colibrì v2.3.0 CUDA build, model files SHA-256-verified (42/42).
Without `--gpu` colibrì ran CPU-only, so the server was started with `--gpu 0 --vram 9` (a 9 GB expert budget, leaving
room for the retriever): 4,093 of 10,240 experts (~40%) in VRAM, the rest in RAM; GPU 9.7 GB used.

**What happened**
- One real question through the full pipeline (Equality Act s.13): correct, cited and verified answer, but
  **266 s** model time cold and **15.8 s** warm (19.4 s end-to-end), vs 1.27 s for the baseline.
- Test run: the first item (Q0004) took 161.8 s; the next requests hit Statute's 300 s HTTP timeout. colibrì's log
  shows the client leaving "while the engine was reading the prompt": reading Statute's ~3k-token prompt (system +
  few-shot + 8 passages) spends ~92 s on routed experts on the CPU, because ~60% of experts are not in VRAM.
  Decode itself was ~36 ms/token (~28 tok/s), in line with colibrì's published 8 GB-card numbers.
- During the run VRAM was full (11.8 / 12.2 GB) and 4.1 GB RAM free. The run was stopped after ~20 minutes with 1 of 75
  items answered; no answer files were written.

| Rule | Result |
|---|---|
| 1–6 (form, safety, quality) | **not measured** — the run could not complete |
| 7 median model ≤ 3.0 s, total ≤ 5.0 s | **FAIL** — 15.8 s warm best case, 160–300+ s per test item |
| 8 whole test without errors | **FAIL** — requests timed out and were cancelled |

**Decision: NOT ADOPTED.** vLLM + Qwen2.5-7B-AWQ stays Statute's default. The quality question (does a 35B MoE cite
better?) is still open: the one answer seen was good, but one answer is not evidence.

**Why, and what would change it.** The bottleneck is prompt reading (prefill) with most experts off the GPU; colibrì's
fast published numbers (~105 tok/s) are on a 24 GB card that holds all experts. On this 12 GB PC the options are:
(a) a quality-only overnight run with a longer client timeout (answers quality, not speed); (b) shorter prompts
(fewer few-shot examples / passages) to cut prefill; (c) a 24 GB+ GPU; (d) a dense model that fits fully in VRAM.
