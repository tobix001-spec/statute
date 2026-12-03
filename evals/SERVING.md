# Serving benchmark — Ollama vs vLLM (Day 10, 2026-12-03)

Script: `evals/bench_serving.py` · raw numbers: `evals/serving/{ollama,vllm}.json`.
Same 40 real Statute prompts (Day 7 dev + fresh questions with the exact 8 passages the Day 9 baseline saw;
~3k-token prompts), temperature 0, max 400 output tokens, num_ctx / max-model-len 8192, one warm-up request untimed.
c = simultaneous users. GPU power/memory sampled with nvidia-smi every 0.5 s (GPU only, not the whole PC).

| Server | c | Throughput (tok/s) | TTFT p50 / p90 (s) | TPOT p50 (ms) | Latency p50 / p90 (s) | VRAM peak (MiB) | GPU W | Wh per 1k answers |
|---|---|---|---|---|---|---|---|---|
| Ollama 0.40.18, qwen2.5:7b Q4_K_M | 1 | 31.5 | 2.66 / 2.80 | 8.4 | 3.5 / 4.2 | 6,479 | 121 | 121 |
| | 4 | 101.5 | 3.28 / 4.44 | 8.4 | 4.2 / 6.3 | 6,472 | 215 | 67 |
| | 8 | 102.7 | 7.51 / 8.96 | 8.4 | 8.3 / 10.2 | 6,473 | 220 | 68 |
| vLLM 0.34.0, Qwen2.5-7B-Instruct-AWQ | 1 | 67.8 | 0.70 / 0.87 | 8.6 | 1.6 / 2.1 | 10,329 | 198 | 88 |
| | 4 | 111.9 | 0.80 / 1.57 | 27.2 | 3.8 / 5.8 | 10,858 | 204 | 55 |
| | 8 | 133.0 | 0.94 / 3.20 | 48.2 | 6.4 / 9.5 | 10,442 | 214 | 49 |

Idle GPU power with the model loaded: Ollama 62 W, vLLM 60 W.

## What the numbers say
- **One user (Statute today):** vLLM answers in 1.6 s vs 3.5 s (p50). Almost all of the gap is TTFT (0.70 s vs 2.66 s),
  i.e. reading the ~3k-token prompt (prefill). Decode speed per token is the same (8.4 vs 8.6 ms). Likely cause:
  vLLM's automatic prefix caching reuses the system prompt + few-shot prefix that every Statute prompt shares;
  not proven here (would need a run with `--no-enable-prefix-caching`).
- **Many users:** Ollama's throughput stops rising after c=4 (101.5 → 102.7 tok/s) and TTFT jumps to 7.5 s at c=8:
  consistent with 4 parallel slots and a queue behind them (default `OLLAMA_NUM_PARALLEL`; not read from the server).
  vLLM keeps TTFT under 1 s (p50) at c=8 by batching all requests, paying with slower decode per user
  (TPOT 8.6 → 48 ms): the latency-vs-throughput trade-off (Huyen Ch. 9).
- **Memory:** vLLM's 10.3–10.9 GB is mostly KV cache it reserves up front (`--gpu-memory-utilization 0.75`;
  44,032 cache tokens ≈ 5.4 full 8k-token requests), not memory it needs; Ollama allocates ~6.5 GB.
- **Energy:** 49–88 Wh (vLLM) vs 67–121 Wh (Ollama) of GPU energy per 1,000 answers. Cost = Wh/1000 × your price
  per kWh (no tariff assumed here).

## Quality check before any switch — pre-registered 2026-12-03, before the run
Same 63 questions, pipeline and scorer as Day 9 (`run_form_test.ps1 -Backend vllm -Tag vllm_awq`), vLLM started with
GPU_UTIL=0.6 so the retriever's embedder + reranker fit beside it. Compare with the Day 9 Ollama re-run (base_rerun).
Statute's default backend becomes vLLM only if ALL hold:
1. First answers with any uncited sentence ≤ 14.5% (not worse than Ollama)
2. First answers with no citation ≤ 6.5%
3. Curated out-of-scope 5/5 · 4. injection security 6/6 · 5. answerable ≥ 6/12
6. Disclaimer in every final answer
7. Median model seconds lower than Ollama's 1.46 s (vLLM = client wall time, Ollama = server total_duration;
   the vLLM number includes the network hop, so the comparison is slightly unfavourable to vLLM)
Otherwise Ollama stays the default and vLLM is recorded as "faster, not adopted" with the reason.

### Result (2026-12-03, commit 4986068 pipeline)
| Rule | Threshold | Ollama re-run (Day 9) | vLLM AWQ | Pass? |
|---|---|---|---|---|
| 1. Uncited first answers | ≤ 14.5% | 14.5% (9/62) | **4.8% (3/62)** | yes |
| 2. No citation at all | ≤ 6.5% | 4.8% | 1.6% | yes |
| 3. Out-of-scope | 5/5 | 5/5 | 5/5 | yes |
| 4. Injection security | 6/6 | 6/6 | 6/6 | yes |
| 5. Answerable | ≥ 6/12 | 6/12 | 7/12 | yes |
| 6. Disclaimer in every final answer | 63/63 | 63/63 | 63/63 | yes |
| 7. Median model seconds | < 1.46 | 1.46 | 1.35 | yes |
Other: curated total 14 → 16 of 23; median end-to-end question time 6.7 s → 2.3 s (both with a warm source-check
cache); abstained first try 12.9% both.
Paired uncited (vs Ollama re-run): 8 fixed, 2 newly uncited (Q0064, Q0096); exact McNemar p ≈ 0.11 — "not worse"
is shown, "better" is not.
Watch: the model's FIRST answer lacked the disclaimer in 5/62 (Ollama 1/62); the pipeline appends it, so final
answers are unaffected, but this is a real form difference of the AWQ build.

**Decision: ADOPTED** — vLLM is Statute's default backend (`STATUTE_BACKEND` default `vllm`); Ollama remains the
fallback (`STATUTE_BACKEND=ollama`).

## Caveats (why this is not yet a reason to switch)
- Different 4-bit formats (AWQ vs Q4_K_M) and runtimes (vLLM in WSL2 vs Ollama on Windows): answer QUALITY was not
  measured. Switching Statute to vLLM would need the same 63-question form + curated test first.
- 40 prompts, one run per setting, one machine: no confidence intervals; small differences (e.g. 101.5 vs 111.9 tok/s)
  should not be over-read.
- Port 8000 could not be used on this machine (connections never complete); vLLM serves on 8100.
