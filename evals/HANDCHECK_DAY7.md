# Day 7 hand-check — full pipeline (retrieve → answer → verify)

Judged by Claude against the full text of each cited passage; reviewed by the user.
Pipeline: Retriever (hybrid RRF + bge-reranker-base, k=8, 1,500 chars/passage) → qwen2.5:7b prompt v1
(temp 0) → check → repair (rejected if it adds sources) → strip → live source check (≥0.80 text match,
not-law parts, version date) → support check (≥0.5 content words) → numbered citations.

## Sets (fixed before any answer was seen)
- **Dev set** `qids[3::10] + qids[7::10]` — used to FIND bugs (3 runs). Not used for the gate.
- **Fresh set** `qids[5::10] + qids[9::10]` — never used for fixes. **The gate is decided on this set.**
- (Day 5 prompt A/B used `qids[0::10]`.)

## Fresh set result (evals/answers/day7_fresh_pipeline.jsonl)
| Verdict | n | qids |
|---|---|---|
| Correct, fully cited | 12 | Q0006 Q0010 Q0030 Q0036 Q0046 Q0056 Q0066 Q0070 Q0076 Q0080 Q0086 Q0100 |
| Correct abstention (no gold retrieved) | 1 | Q0026 |
| Accurate but weak | 2 | Q0060 (intro stripped, 5 sources), Q0090 (vague) |
| Wrong law / misleading / uncited claim | **0** | — |
| Abstained but could have answered (safe failure) | 5 | Q0016 Q0020 Q0040 Q0050 Q0096 |

**Gate: PASSED** — every claim cited; no wrong or misleading citations; all failures fail safe ("No provision found").

## Over-abstention causes (25%)
1. Model wrote no citations at all (Q0020, Q0050) → output-form issue (Day 9 fine-tuning candidate).
2. Lexical support check false negative on paraphrase (Q0040, Q0096) → candidate: LLM judge (Huyen Ch. 3).
3. Model cited a signature block (Q0016); retrieval surfaces signature/note chunks (Q0026: all 5) → Day 8 data quality.

## Dev set history (for the record)
- Run 1: 11 good + 1 correct abstain, 1 weak, 7 bad (incl. 1 wrong-jurisdiction citation, 1 fragment).
- Run 3 (after fixes): 12 good + 1 correct abstain, 3 weak, 4 bad → remaining bugs fixed, then fresh set run.

## Bugs found and fixed on Day 7
final checks ran after renumbering; repair could swap correct sources for wrong ones; abstentions carried
claims; version unknown for /made and /enacted; sentence split at "etc."; label on its own line; slow source
crashed the run; interrupted run overwrote results.
