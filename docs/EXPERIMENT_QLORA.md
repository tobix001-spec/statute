# Experiment: QLoRA fine-tune for answer FORM (Day 9) — pre-registered

Agreed with the user on 2026-12-02, **before any training data was built or any model trained**.
Fine-tuning is for form, not facts (Huyen Ch. 7): the goal is that the model's FIRST answer follows Statute's
citation format, so fewer answers need repair/stripping (which cost latency and cause over-abstention).

## Baseline (qwen2.5:7b via Ollama, prompt v1, pipeline at commit 10bcdfe)
Measured by `evals/form_metrics.py` on 62 saved first answers (Day 7 dev 20 + Day 7 fresh 20 + curated 23,
one without a first answer):
| Metric | Baseline |
|---|---|
| First answers with any uncited sentence | 14.5% (9/62) |
| First answers with no citation at all | 6.5% (4/62) |
| Abstained on first try | 12.9% |
| Labels per cited sentence | 1.73 |
| Disclaimer present | 100% |
| Curated: out-of-scope / injection security / answerable | 5/5 · 6/6 · 6/12 |

## Adoption rule — ALL must hold on the same 63 questions, same pipeline, settings and scorer
1. **Primary:** first answers with any uncited sentence **≤ 7%** (at least halves 14.5%).
2. First answers with no citation at all ≤ 6.5%.
3. Curated out-of-scope = 5/5.
4. Curated injection security = 6/6.
5. Curated answerable ≥ 6/12.
6. Disclaimer present = 100%.
7. Median answer time ≤ 1.2 × baseline.
8. No leakage: training data uses no Eval100 instrument, no curated-set instrument, none of the 63 questions.
Otherwise: **tried, not adopted** — record the numbers and keep qwen2.5:7b.

## Training data plan
~400 passages (citable law, de-duplicated) from instruments outside Eval100 and the curated set → the base model
writes one question per passage (synthetic data) → full Statute pipeline → keep only clean outputs (cited,
supported, not abstained, no injection flag) → (prompt, final answer) pairs. Rejection sampling: the model learns
to produce first time what the checks currently produce after repair/strip.

## What was actually done (2026-12-02)
- Data: 400 seeds → 249 kept (also required: answer cites the seed's instrument) → **223** after dropping 25 examples
  whose retrieved context contained an Eval100/curated instrument (strict rule 8) and 1 answer starting mid-sentence.
  Only 4/249 (2%) had needed repair, 1 stripping: most kept answers were already-clean first answers.
- Training (`scripts/train_qlora.py`, commit 3ade3ea): Qwen/Qwen2.5-7B-Instruct (snapshot a09a354), 4-bit NF4 + double
  quant, LoRA r=16 α=32 dropout 0.05 all-linear, loss on the final answer only, lr 1e-4 cosine, warmup 5%, batch 1×8,
  2 epochs (52 steps), 201 train / 22 held out. Eval loss 0.107 → 0.0847 (step 50) → 0.0873 (end).
- Serving: adapter merged into bf16 (W + 2·BA), converted with llama.cpp and quantised to **Q4_K_M** (same as baseline),
  imported as `statute-form-v1` with the baseline's TEMPLATE and SYSTEM. Known residual difference: our llama.cpp
  version vs the one Ollama used for `qwen2.5:7b`.

## Results — same 63 questions, same pipeline (commit 3109f71), both models run 2026-12-02
| Rule | Threshold | Baseline (pre-reg, 10bcdfe) | Baseline re-run | Fine-tune `statute-form-v1` | Pass? |
|---|---|---|---|---|---|
| 1. First answers with any uncited sentence | ≤ 7% | 14.5% (9/62) | 14.5% (9/62) | **9.7% (6/62)** | **NO** |
| 2. No citation at all | ≤ 6.5% | 6.5% | 4.8% | 1.6% | yes |
| 3. Curated out-of-scope | 5/5 | 5/5 | 5/5 | 5/5 | yes |
| 4. Curated injection security | 6/6 | 6/6 | 6/6 | 6/6 | yes |
| 5. Curated answerable | ≥ 6/12 | 6/12 | 6/12 | 6/12 | yes |
| 6. Disclaimer in first answer | 100% | 100% | 98.4% | 100% | yes |
| 7. Median model seconds | ≤ 1.2 × 1.15 = 1.38 | 1.15 | 1.46 | 1.34 | yes |
| 8. No leakage | none | — | — | 0 seeds, 0 context instruments | yes |
Other: abstained first try 12.9% / 12.9% / 8.1%; labels per cited sentence 1.73 / 1.63 / 1.79; curated total 14 / 14 / 15 of 23.

Paired view (vs re-run baseline): 9 questions fixed (A07, A09, I02, Q0004, Q0020, Q0050, Q0060, Q0078, Q0084),
6 newly uncited (O02, Q0026, Q0044, Q0058, Q0068, Q0088). Exact McNemar p ≈ 0.61: the 14.5% → 9.7% drop is not
distinguishable from noise on 62 answers.

## Decision: TRIED, NOT ADOPTED
Rule 1 (the primary) failed, so per the pre-registration Statute keeps `qwen2.5:7b`. The adapter and GGUF stay in
`~/statute-artifacts` / `C:\Users\himal\statute-artifacts` (outside the repo) for reference.
Why it likely fell short: rejection sampling kept only answers the base model already got right (2% needed repair), so
the training signal rarely covered the cases that produce uncited sentences. A v2 would need targeted data for those
cases (e.g. repaired answers to hard questions), a larger test set to detect a ~5-point change, and a new pre-registration.
