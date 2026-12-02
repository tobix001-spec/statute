# Experiment: QLoRA fine-tune for answer FORM (Day 9) — pre-registered

Agreed with the user on 2026-12-02, **before any training data was built or any model trained**.
Fine-tuning is for form, not facts (Huyen Ch. 7): the goal is that the model's FIRST answer follows Statute's
citation format, so fewer answers need repair/stripping (which cost latency and cause over-abstention).

## Baseline (qwen2.5:7b via Ollama, prompt v1, pipeline at commit ca527ee)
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
