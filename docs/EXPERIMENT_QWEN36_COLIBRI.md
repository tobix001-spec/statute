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

## Result
(not run yet)
