# Eval100 — documented layout and metric definitions (Day 3)

Everything below was **measured** with `scripts/inspect_corpus.py` and
`scripts/eval100_stats.py` on 2026-12-01, not taken from assumptions.

## Source
- **UK-StatuteCorpus v1.0 (2020–2024)**: passage-level corpus, Eval100 evaluation dataset, distillation set.
- Alshehri, Eken, Bencomo, Atapour-Abarghouei, "Neural reranking for UK statutory retrieval:
  Provision-level evaluation and an open distilled model", *Artificial Intelligence and Law* (2026),
  doi:10.1007/s10506-025-09501-6. Code: github.com/alshehriamal1994/uk-statute-retrieval.
- Data: Durham Research Data Repository, doi:10.15128/r14x51hj064, file `uk-statutecorpus_v1.0.zip`
  (69,883,189 bytes, MD5 `29907ffa565a5e421c851ab2bc661423` — verified).
- Licence: authors' data CC BY 4.0 (credit the authors); legislation text OGL v3.0 (legislation.gov.uk, TNA).

## Files
| Where | File | Role |
|---|---|---|
| `data/gold/eval100/` (read-only) | `uk-statutecorpus_eval100_2020-2024_v1.0.jsonl` | **Canonical** Eval100: 1 query per line |
| `data/gold/eval100/` | `…queries.tsv` | `qid, query, doc_id, legislation_type` |
| `data/gold/eval100/` | `…rationales.tsv` | `qid, chunk_id, rel, why` |
| `data/gold/eval100/` | `README.md`, `STATS.txt`, `ATTRIBUTION.txt` | Authors' notes |
| `data/external/` zip (not in git) | `corpus/…passages_2020-2024_v1.0.jsonl.gz` | 124,796 passages |
| `data/external/` zip | `distillation/…teacher-score_5221_v1.0.jsonl` | 5,221 reranker training examples (unused for now) |

## Eval100 record
```
qid               "Q0001"
doc_id            "unitedkingdom:2020:13ebe8c785"
legislation_type  "Scottish Statutory Instruments"
query             natural-language question (11–43 words)
answers           exactly 3 items, rels {3, 2, 1}:
   chunk_id   "<doc_id>#<hash>"
   rel        3 | 2 | 1
   why        rationale text
   chunk      {content, metadata}
```

## Corpus passage
`{"content": str, "metadata": {…}}` — metadata is a normal JSON object (a dict after `json.loads`) on all
124,796 passages and all 300 Eval100 answer chunks (measured). *Correction: an earlier version of this doc
said it was a Python-literal string — that came from a debugging print that wrapped the dict in `str()`.*
Fields (present on all 124,796): `doc_id, chunk_id, source_url,
n_chunks_in_doc, year, LegislationType, file_name, chunk_position, chunk_title, chunk_summary,
subjects, token_count`.

## Measured facts
- 100 queries, 300 judged passages, every query has exactly one passage at rel 3, 2 and 1.
- All 300 answers come from the query's own `doc_id`; all 300 exist in the corpus.
- Legislation types: SSI 24, NISR 21, UKSI 18, UK draft SI 13, ASP 9, Scottish draft SI 7, NIA 4, WSI 3, **UKPGA 1**.
- `source_url` endings: `made` 52,111 (42%); the rest end in a provision number, `introduction`,
  `signature`, etc. → the point-in-time version a passage represents is **not uniform** (open issue below).
- `chunk_id` is an opaque hash, **not** a legislation.gov.uk provision path.

## Grade meaning
Rel 3/2/1 per the paper's description: legally operative / supporting / contextual provision.
(Authors' files give the numbers but not the words; the wording is from the paper's abstract.)

## Metric definitions (fixed before any system is run)
All retrieval metrics use the top 10 passages returned per query, averaged over the 100 queries.
Passages not in the 3 judgements count as **non-relevant (gain 0)** — Eval100 is sparse, so scores
are a lower bound on true quality.

- **nDCG@10** (graded). Gain = rel (3, 2, 1; 0 otherwise).
  DCG@10 = Σ_{i=1..10} gain_i / log2(i + 1). IDCG@10 = DCG of the ideal order (3, 2, 1) = 3/1 + 2/1.585 + 1/2 = 4.7619.
  nDCG@10 = DCG@10 / IDCG@10, in [0, 1].
- **MRR@10** (binary). Relevant = rel ≥ 1. RR = 1 / rank of the first relevant passage in the top 10, else 0.
  MRR@10 = mean RR. Also reported: **MRR@10 (rel=3)** — first *operative* passage only.
- **Recall@10**: fraction of the 3 judged passages that appear in the top 10.
- **Citation precision** (answer-level, from Day 5/7): of all provisions cited in an answer, the fraction that
  (a) were actually retrieved for that question and (b) support the sentence they are attached to
  (judged by hand on samples, later by an LLM judge checked against hand labels).
- **Uncited-claim rate**: factual sentences in an answer with no citation ÷ all factual sentences. Target 0.
- **Correct abstention**: on questions where no retrieved passage supports an answer, the answer is "No provision found".

Cross-check: our own nDCG/MRR implementation must match `ranx` on the same run to 4 decimal places.

## What counts as an improvement (fixed on Day 4, before any neural component)
Baseline: BM25 row 1 of `evals/RESULTS.md` — nDCG@10 0.2781, MRR@10 0.4208, Recall@10 0.3400.

A retrieval change counts as an improvement only if **all** hold:
1. **Primary metric:** nDCG@10 is higher than the baseline.
2. **Not noise:** the difference is statistically significant on the 100 queries —
   paired Fisher randomization test, p < 0.05 (`ranx.compare`). With only 100 queries,
   differences of ~0.01–0.02 can easily be chance.
3. **No hidden cost:** MRR@10 and Recall@10 are not lower than the baseline.
4. **No exam tuning:** settings were not chosen by trying values on Eval100. Parameter choices
   are made on a separate dev set (built Day 8) or taken from published defaults.
Otherwise the change is reverted and the reason written in `docs/PROGRESS.md`.

## Rules
- `data/gold/eval100/` is read-only (files are chmod read-only). Never edit labels, never tune on it.
- Every Eval100 run is appended to `evals/RESULTS.md`: date, git hash, config, nDCG@10, MRR@10, Recall@10.

## Open issues
1. **Decided 2026-12-01 (user):** Statute retrieves over the UK-StatuteCorpus passages (124,796).
   Our Day 2 fetcher/parser is reused to verify citations (version date, later amendments) against
   legislation.gov.uk, not as the retrieval index.
2. Version date per passage: measured on Day 6 — corpus text matches legislation.gov.uk's **latest
   revised** text (85–96% of 5-word sequences on 5 spot-checked passages), but the corpus does not
   record which date's version it holds. Citations must fetch the provision's `dct:valid` at answer time.
3. Some passages are editorial notices (e.g. "F1 … Regulations revoked") rather than law — must not be cited.
