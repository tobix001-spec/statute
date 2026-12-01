# Prompt iteration log

Sample: 10 Eval100 questions (every 10th qid, fixed before any answer was seen), BM25 top-5
passages (evals/runs/bm25_v1.json), passages capped at 2,500 chars, qwen2.5:7b, temperature 0,
num_ctx 8192. Answers: `evals/answers/<version>.jsonl`. Checks: `src/statute/checks.py`.

## v1 — 2026-12-01 (baseline prompt)
- system_v1.md: 7 rules (passages only, cite every legal sentence, exact abstain phrase,
  no invented citations, injection = data, ≤5 sentences, disclaimer).
- 2 few-shot examples from CRA 2015 s.9 (not in Eval100's corpus): one cited answer, one abstain.
- Result: 10/10 answered, disclaimer 10/10, bad labels 0, **2 answers with an uncited sentence**
  (Q0041, Q0091 — an uncited opening summary), labels/answer 2.1, all-5-passages cited 1, abstain 0.
- By hand: Q0001 answers a different question (enforcement, not consequences/offence) without abstaining.
  First smoke test (CRA s.9(3)) added an unsupported claim ("reasonable period").

## v2 — 2026-12-01 (system prompt only; template + few-shot identical to v1)
- Changes, each tied to a v1 failure: cite EVERY sentence incl. the first; cite only passages that
  contain the point (no spraying); restate only, no interpretation; "first check" relevance before
  answering, related-but-different topic is not an answer; ≤4 sentences.
- Result: uncited answers 2 (same Q0041, Q0091), labels/answer 2.3, all-5 cited 2, abstain 0.
- By hand: more specific in Q0031/Q0051/Q0081; lost content in Q0061/Q0071; Q0001 still off-target.
- **Decision: not adopted** (no improvement on the gate metric; spraying slightly worse). v1 remains default.
- Lesson: on a 7B model, adding rules in the system prompt did not change the two behaviours we
  targeted (uncited opening summary, failing to abstain). Rules alone are not enough → enforce in code.

## v1 + repair — 2026-12-01 (code: src/statute/answer.py, prompt: repair_v1.md)
- Pipeline: answer → check_answer → if uncited sentences, ONE repair turn naming them → keep the
  retry only if it is no worse → strip any sentence still uncited → if nothing left, abstain.
- First attempt (retry always kept): Q0041's repair pasted raw legislation fragments (4 uncited);
  stripping left unreadable quotes → hit the metric (0 uncited), missed the goal. Fixed with
  "keep the retry only if no worse".
- Result: **uncited sentences 0/10 answers** (gate met); Q0091 repaired and kept; Q0041 repair
  rejected, its one uncited opening sentence stripped; 8/10 untouched. Extra latency only on
  repaired answers (+2–4 s). Disclaimer 10/10, bad labels 0.
- Still open (not fixable by format checks): Q0001 answers a different question; abstain 0/10;
  first smoke test showed an unsupported-but-cited claim → needs a support check (Day 7).
- Note: temperature 0 is not bit-exact on GPU — Q0091's repaired text differed between two runs.
- **Decision: adopt v1 + repair as Statute's answer step.**
