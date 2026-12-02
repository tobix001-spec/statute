# Corpus data quality (Day 8)

Audit: `scripts/data_quality.py` (counts) and `scripts/inspect_flags.py` (random examples, seed 8).
Rules: `src/statute/quality.py` — the single rulebook used by the audit, the verifier and the prompt builder.
Tests: `tests/test_quality.py` (real examples from this audit).

## Result — 124,796 passages
| Kind | Passages | Share | Citable? |
|---|---|---|---|
| Law | 100,584 | 80.6% | yes |
| Repealed / revoked text (editorial markers) | 9,087 | 7.3% | no |
| Signature block | 8,507 | 6.8% | no |
| Explanatory note ("not part of the Regulations") | 3,787 | 3.0% | no |
| Whole-instrument PDF copy (`/pdfs/`) | 2,420 | 1.9% | no |
| Note as to earlier commencement | 411 | 0.3% | no |
| *Flag:* prospective (not yet in force) | 3,982 | 3.2% | yes, with warning |
| *Flag:* longer than 512 tokens (embedding truncated) | 25,702 | 20.6% | yes |
| *Flag:* exact duplicate text | 19,078 in 8,953 groups | 15.3% | keep one per group |
| *of which* draft + made pairs | 7,895 groups | | |

## Decisions
1. **Do not delete** non-law passages from the index: Eval100 grades some notes as rel 1, so removing them
   would change retrieval scores and break comparison with every earlier RESULTS.md row.
2. **Keep them out of the answer prompt** and never accept them as citations (verifier status `not_law` / `repealed`).
3. **Deduplicate** by text hash when building the prompt, so draft + made copies don't take two of the 8 slots.
4. **Warn** on prospective provisions in citations.

## Bug found by this audit
The Day 7 rule treated any passage containing the word "revoked" as editorial. 1,155 passages without any
editorial marker were flagged — they are operative revocations, e.g. "3. The Proceeds of Crime Act 2002
(…Code of Practice) Order 2021 is revoked." (uksi/2024/542 art. 3). Fixed: only editorial markers count
("Textual Amendments", leading F-number, dot leaders, "(revoked)" in a title).
