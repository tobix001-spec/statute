# Progress

## Day 1 — 2026-11-30 / 12-01 — Setup — GATE PASSED
Gate evidence:
- Windows nvidia-smi: RTX 5070, KMD 621.24, CUDA UMD 13.5, 12227 MiB (~1.5 GB used by display)
- WSL2 nvidia-smi: same GPU visible in Ubuntu 24.04.5
- ollama ps: qwen2.5:7b 4.8 GB, 100% GPU, ctx 4096 (Ollama 0.40.18 on Windows)
- torch 2.15.0+cu132, torch.cuda.is_available() True, capability (12,0), GPU matmul OK
- Docker 29.10.1 / Compose v5.8.1; pgvector/pgvector:pg17; CREATE EXTENSION vector -> 0.8.7
- First commit b9df520
Environment: uv 0.13.10; DB on 127.0.0.1:5432, creds in .env (gitignored)
Moved (2026-12-01, user's choice): repo now in C:\Users\himal\OneDrive\Desktop\Project.
- venv recreated at ~/.venvs/statute (torch 2.15.0+cu132, cuda True, numpy 2.5.4)
- compose pinned `name: statute` -> same volume statute_statute_pgdata; vector 0.8.7 confirmed
- git: use Windows git here (WSL git fails chmod on /mnt/c); fsck OK
- old copy ~/statute kept until user confirms deletion
Broke / fixed:
- WSL2 "Virtual Machine Platform" off -> wsl --install --no-distribution + reboot
- PowerShell->wsl quoting mangled git config -> run commands from .sh files
## Day 2 — 2026-12-01 — Spec + ingest (block 1)
Done:
- SPEC.md v0.1 drafted (awaiting user review)
- src/statute/fetch.py: whole-Act /data.xml -> data/raw/<act>/<dct:valid>.xml + .json sidecar (url, sha256, licence)
- src/statute/clml.py: CLML -> provisions JSONL (stable ID, citation, title, heading path, text, url,
  version_url, version_date, extent, status, unapplied-effects flag)
- 3 Acts: CRA 2015 c.15 (434, v2026-10-29), EqA 2010 c.15 (561, v2026-10-30), ERA 1996 c.18 (527, v2026-10-30)
  = 1522 provisions, 1522 unique IDs, 0 missing version_date/url
- tests: 8 passing (fixtures: CRA s.9, ERA s.43K)
- spot-check: 10 random provisions, pinned version_url HTTP 200, text identical to per-provision feed
Broke / fixed:
- editable pip install fails on /mnt/c (chmod) -> .pth file in ~/.venvs/statute pointing at src/
- per-provision DocumentURI carries a /YYYY-MM-DD suffix -> stable_id() strips it
- literal newlines inside CLML text -> whitespace collapsed; only block elements start lines
- table cells ran together -> " | " separators
- CRA NumberOfProvisions 472 vs 434 parsed: the 38 extra P1s are BlockAmendment text quoted into other Acts (correctly excluded)
Known limits: "orLocal Health Board" (ERA s.43K) — adjacent amendment elements with no space in source; spot-check uses the same parser both sides (consistency, not independent truth)

## Day 2 — block 2 — Full environment
- pyproject.toml declares every 14-day dependency (core + retrieval/eval/finetune/dev groups); uv.lock pins 141 packages
- scripts/setup_wsl.sh = one-command rebuild (uv sync -> ~/.venvs/statute, .pth link, .env, db up, verify)
- scripts/verify_env.py: python, imports, torch+CUDA, bitsandbytes 4-bit on GPU, pgvector, ollama, tests -> 7/7 OK
- Broke/fixed: WSL could not reach Windows Ollama (127.0.0.1 only, WSL NAT) -> ~/.wslconfig networkingMode=mirrored + wsl --shutdown
- DB container now restart: unless-stopped
- Deferred: vLLM gets its own env on Day 10 (pins its own torch)


## Day 2 — block 3 — Concepts by experiment + gate
- Tokens: s.9(1) 21 words = 22 tokens; "goods" 1, "the" 1, "Pblock" 2, "antidisestablishmentarianism" 6
- Context: CRA 2015 whole Act (62,164 words) -> model read 2,050 tokens at num_ctx 4096, 4,098 at 8192
  (Ollama keeps ~num_ctx/2 when over). Asked for s.9(1): model confidently quoted a letting-agent
  schedule paragraph instead. User: "didn't [see it], [answered] confidently".
- Sampling: demo prepared but skipped by user; decision recorded: temperature 0.
- Teaching style switched to code-along (AGENTS.md). User rebuilt the fetcher as src/statute/my_fetch.py
  (pieces 1–5; CLI tests 2–3 skipped). Parser rebuild skipped (user chose to move on).
- Windows venv ~/.venvs/statute-win + .vscode config: Antigravity Run uses project env (confirmed).
- SPEC.md reviewed: E&W default + flag other extents; CLI then web UI Day 11+; qwen2.5:7b v0.
DAY 2 GATE: PASSED (SPEC reviewed; 3 Acts parsed with IDs; tokens/context demonstrated by
user's own runs; sampling covered by decision only — noted as a gap).
Next (Day 3): download Eval100, document its real layout, eval harness skeleton, metric definitions.

## Day 3 — 2026-12-01 — Evaluation methodology (block 1)
- Found Eval100 = UK-StatuteCorpus v1.0 (Alshehri et al., AI & Law 2026; Durham doi:10.15128/r14x51hj064, CC BY 4.0 + OGL)
- scripts/get_corpus.py: downloaded zip, MD5 verified; scripts/inspect_corpus.py: Eval100 -> data/gold/eval100 (read-only)
- scripts/eval100_stats.py: 100 q / 300 judgements, (1,2,3) per query, 300/300 answers in own doc and in corpus,
  only 1/100 UKPGA; source_url version not uniform (42% /made)
  CORRECTION (Day 4): metadata is a real JSON dict on all 124,796 passages (tutor misread a str() debug print);
  bm25_baseline.py crashed on ast.literal_eval(dict) -> use p["metadata"]["chunk_id"] directly
- docs/EVAL100.md: layout + metric definitions (nDCG@10 graded, MRR@10 binary + rel=3, Recall@10, citation precision)
- DECISION (user): retrieve over the UK-StatuteCorpus passages; Day 2 fetcher/parser used for citation verification
- src/statute/metrics.py (nDCG@10, RR@10 with min_rel, Recall@10) + tests/test_metrics.py (4 hand-worked tests)
- evals/run_eval100.py: dummy oracle 1.0 / reversed nDCG 0.7900, MRR 1.0, MRR(rel=3) 0.3333 / wrong 0.0;
  all match ranx to 4 dp. (Tutor's hand-calc 0.7045 was wrong; code + ranx agree on 0.7900.)
DAY 3 GATE: PASSED (harness runs on dummy data; metrics defined in docs/EVAL100.md)

## Day 4 — 2026-12-01 — Baseline (Huyen Ch. 4)
- evals/bm25_baseline.py: bm25s 0.3.17, k1 1.5, b 0.75, english stopwords, no stemmer, text=content;
  124,796 passages loaded 3s, indexed 19s
- BM25 baseline: nDCG@10 0.2781 | MRR@10 0.4208 | MRR@10(rel=3) 0.2421 | Recall@10 0.3400 (ranx matches)
- evals/record_result.py appends rows (date, git hash, config, metrics) to evals/RESULTS.md
- Improvement rule written in docs/EVAL100.md before any neural component
DAY 4 GATE: PASSED (baseline exists before any neural component; improvement criteria stated)

## Day 5 — 2026-12-01 — Prompt engineering (Huyen Ch. 5)
- src/prompts/: system_v1/v2.md, user_v1/v2.md, fewshot_v1/v2.json (CRA s.9 examples, not from Eval100), repair_v1.md,
  ITERATION_LOG.md. Code: src/statute/prompting.py (build messages, context guard, temp 0, num_ctx 8192),
  checks.py (format checks), answer.py (check -> repair once -> keep-if-not-worse -> strip -> abstain fallback)
- Sample: 10 Eval100 q (every 10th), BM25 top-5, passages capped 2,500 chars
- A/B: v1 uncited-answers 2/10, v2 2/10 (spraying slightly worse) -> v2 NOT adopted
- v1 + repair: uncited 0/10, disclaimer 10/10, bad labels 0 -> adopted
- Broke/fixed: checker missed [P4, P5] + split at "No." (fixed); 2/10 skipped by context guard (passage cap);
  repair made Q0041 worse (keep-if-not-worse rule); tutor's edit instructions not applied by user -> Claude applied
- Tests: 16 passing (clml 8, metrics 4, answer 4 with fake model)
- Open: Q0001 off-target without abstaining; abstain 0/10; unsupported-but-cited claims need Day 7 support check
DAY 5 GATE: PASSED (A/B on the same 10 questions with numbers; no uncited answers in the sample)

## Day 6 — 2026-12-01 — RAG retrieval (Huyen Ch. 6)
- Chunking: kept the corpus's own passages (Eval100 scores those chunk_ids); 25,702/124,796 (21%) exceed 512 tokens
  and are truncated for embedding
- bge-small-en-v1.5 (384-d): 374 passages/s probe, full corpus 3.9 min, 0.76 GB VRAM; pgvector table `passages` + HNSW cosine
- Dense only: nDCG 0.3154 / MRR 0.4272 / R@10 0.36 — vs BM25 better 45, worse 34; Fisher p>=0.05 -> NOT adopted
- Hybrid RRF (k=60 from Cormack 2009, depth 100 each): nDCG 0.3278ᵃ / MRR 0.4907ᵃ / R@10 0.38;
  better 49, worse 23 -> passes all 4 improvement rules -> ADOPTED (new bar: 0.3278)
- + bge-reranker-base on hybrid top-100: nDCG 0.3950ᵃ (sig. vs hybrid) / MRR 0.5684 / MRR(rel=3) 0.3836 / R@10 0.43;
  better 48, worse 29; 0.64 s/query rerank cost -> ADOPTED (new bar: 0.3950). Paper's distilled reranker NOT used
  (trained on the corpus's distillation set; overlap with Eval100 unverified -> possible leakage)
- Spot-check (scripts/spot_check_passages.py, seed 6): 12,604 instruments indexed; 5/5 URLs resolve;
  text match 85-96% of 5-word sequences vs legislation.gov.uk LATEST (revised) text. First checker (char
  snippets) wrongly failed: CLML stores <Pnumber>1</Pnumber>, corpus has rendered "(1)"/"25.—".
  Findings: corpus = revised text but NO version date recorded -> Statute must fetch dct:valid at answer time
  (Day 7, reuse fetch.py); some passages are editorial/revoked notices ("F1 ... revoked") -> filter (Day 8).
DAY 6 GATE: PASSED (20+ instruments: 12,604; 5 passages spot-checked vs source/URL/version; nDCG@10 0.3950 vs
BM25 0.2781 and MRR@10 0.5684 vs 0.4208, each stage significant vs the previous adopted system)

## Day 7 — 2026-12-02 — Pipeline + verifier (Huyen Ch. 6 agents)
- src/statute/retrieve.py (Retriever class; reproduces nDCG 0.3950 exactly), verify.py (live source check:
  version date incl. as made/as enacted, text match >=0.80, not-law parts, retry, no caching of failures),
  pipeline.py (ask_statute: k=8, 1,500 chars, support check >=0.5, numbered citations, abstain path)
- Hand-check: see evals/HANDCHECK_DAY7.md. Fresh set: 12 good + 1 correct abstain, 2 weak, 0 wrong/uncited,
  5 safe over-abstentions. Tests: 25 passing.
DAY 7 GATE: PASSED (20 fresh answers checked by hand; every claim cited; failures fail safe)
Open: over-abstention 25%; Q0001-style ranking misses (operative passage at rank 9-10); duplicate draft/made
passages use slots; signature/note chunks in candidates.
Next (Day 8, Huyen Ch. 8): curated Q&A set + data-quality checks (incl. not-law chunks); prompt-injection tests

## Day 8 — 2026-12-02 — Dataset engineering + guardrails (Huyen Ch. 8, 5, 10)
- Corpus audit (docs/DATA_QUALITY.md): 80.6% citable law; 19.4% not (signature 6.8%, repealed 7.3%, notes 3.0%,
  PDFs 1.9%, earlier-commencement 0.3%); 15.3% exact duplicates (7,895 draft+made pairs); 3.2% prospective
- Bug found by audit: Day 7 "revoked" rule blocked 1,155 operative revocations -> src/statute/quality.py (one rulebook)
- Pipeline: fetch 16, give model 8 citable de-duplicated passages; prospective warning in citations
- Curated set v1 (23 items) + evals/check_curated.py (0 problems); Norton blocked Claude writing injection strings ->
  user created qa_injection_v1.jsonl
- src/statute/guard.py: detect + remove instruction sentences in question and passages, flag in answer
- evals/run_curated.py: 14/23 (out-of-scope 5/5, injection security 6/6, answerable 6/12) — evals/CURATED_RESULTS.md
- Tests: 34 passing
DAY 8 GATE: PASSED (smuggled instructions ignored and flagged in 6/6, question and passage injection)
Top finding: titles not indexed -> retrieval misses instrument-specific questions (try title+content, re-measure Eval100)

## Day 9 — 2026-12-02 — QLoRA fine-tune for answer FORM (Huyen Ch. 7, 8)
- Pre-registered adoption rules first (docs/EXPERIMENT_QLORA.md), then data, then training
- SFT data: 400 seed passages (no Eval100/curated instrument) -> synthetic question (qgen_v1) -> full pipeline ->
  keep clean only + grounding filter (must cite seed instrument): 249 kept; dropped 25 with an excluded instrument in
  retrieved context + 1 bad form -> 223 (data/sft/form_v1_train.jsonl). Only 2% had needed repair (low headroom)
- Bug found: model cited [P9] with 8 passages -> crash; fix drop_bad_labels() in pipeline + test (35 passing)
- QLoRA: Qwen2.5-7B-Instruct NF4, LoRA r16/a32 all-linear, completion-only loss, Liger; 2 epochs, 52 steps, 22 min,
  peak 7.5 GiB; eval loss 0.107 -> 0.085 (min step 50), flat/up in epoch 2 (mild overfit)
- Import: shard-wise merge (RAM ~4 GB) -> llama.cpp GGUF Q4_K_M (Ollama -q has no K-quants) -> statute-form-v1,
  baseline TEMPLATE/SYSTEM copied: only the weights differ
- 63-question test, both models same day, same pipeline: uncited first answers 14.5% -> 9.7% (primary rule <= 7%: FAIL);
  paired 9 fixed vs 6 newly uncited (exact McNemar p ~ 0.61, not significant); all other rules passed
DAY 9 RESULT: TRIED, NOT ADOPTED — keep qwen2.5:7b (pre-registered rule 1 not met). Gate (experiment run and recorded): PASSED
Lesson: rejection-sampled data from the same model mostly re-teaches what it already does; the hard cases were filtered out

## Day 10 — 2026-12-03 — Inference optimisation and serving (Huyen Ch. 9)
- vLLM 0.34.0 in its own WSL venv (~/.venvs/vllm; pins torch 2.14.0+cu130, sm_120 ok); frozen list env/vllm-requirements.txt
- Model Qwen/Qwen2.5-7B-Instruct-AWQ (5.6 GB); KV cache 44,032 tokens (0.75 of 12 GB); prefix caching on
- Port 8000 unusable on this machine (TCP connect never completes, WSL or Windows; 8100 fine) -> vLLM on 8100
- evals/bench_serving.py on 40 real Statute prompts, c=1/4/8 (evals/SERVING.md):
  one user: vLLM latency p50 1.6 s vs Ollama 3.5 s (TTFT 0.70 vs 2.66 s; decode same ~8.5 ms/token)
  8 users: vLLM 133 vs Ollama 103 tok/s, TTFT p50 0.94 vs 7.51 s (Ollama queues after 4); GPU energy 49 vs 68 Wh/1k answers
- Quality check (pre-registered, 63 questions): uncited first answers 4.8% vs 14.5%, answerable 7/12, OOS 5/5,
  injection security 6/6, final disclaimer 63/63, median model 1.35 s vs 1.46 s -> all rules pass
DAY 10 RESULT: vLLM ADOPTED as default backend (STATUTE_BACKEND=vllm; Ollama fallback). Gate: PASSED (user confirmed 2026-12-03)

GitHub (2026-12-02): private repo tobix001-spec/statute created, origin set, NOT pushed yet.
  Cause: Git for Windows install is missing usr\bin\sh.exe + bash.exe -> credential helper "!gh auth git-credential"
  can't run -> silent exit 128. Fix (user, admin): winget install --id Git.Git -e --force, then git push -u origin main.
Next (Day 7, Huyen Ch. 6 agents): wire retrieval -> answer; citation verifier (version date fetch, support check);
"no provision found" path; 20 answers checked by hand

Day 2 old next-list: gate items — user explains tokens/context/sampling; user reviews SPEC.md; model choice

Day 2 plan (original): SPEC.md; tokens/context/sampling; choose 7-8B model; legislation.gov.uk /data.xml fetcher; ingest 3 Acts
Open questions: Antigravity WSL remote support; Ollama update 0.40.19 available

## Day 11 — 2026-12-03 — Architecture, observability, web UI (Huyen Ch. 10)
- docs/ARCHITECTURE.md: layers = context construction -> guardrails -> model gateway (STATUTE_BACKEND) -> observability
- Pipeline returns stage timings (retrieve / answer / verify / total)
- src/statute/logs.py: one JSONL record per request in ~/statute-artifacts/logs (outside repo/OneDrive): request id,
  config (backend, model, prompt version, K, POOL, commit + "-dirty"), retrieved + cited chunks, guardrail events, timings
- src/statute/cli.py: python -m statute.cli "question"
- src/statute/web.py (FastAPI 0.165.1, uvicorn 0.55.0; dependency group "web") on 127.0.0.1:8200 + static/index.html
  (textContent only, links only to legislation.gov.uk, disclaimer always shown); input 3-1000 chars else HTTP 422
- Checked live: answerable 1.9 s cited, out-of-scope -> "No provision found.", empty -> 422; tests 38 passing
- Seen in first log: Budget Act question cites 4 near-identical Budget Acts (only [3] is the Act asked about) -> Day 13
- Streamlit UI (src/statute/ui.py, 127.0.0.1:8501): chat, example questions, source cards (live-check badge,
  provision text, link), abstain explanation, injection notice, server status, thumbs feedback -> feedback log
DAY 11 GATE: PASSED (user confirmed 2026-12-03)

## Day 12 — 2026-12-03 — User feedback and corpus growth (Huyen Ch. 10)
- Streamlit thumbs-down reasons (6 fixed reasons + comment) -> feedback log; evals/feedback_report.py joins ratings
  to request logs (first report: 3/10 rated, 1 thumbs-down on an out-of-scope question)
- Feedback + Day 11 logs showed core older Acts missing (corpus is 2020-24 only). User chose 4 areas.
- Corpus expansion v1 (docs/CORPUS_EXPANSION.md, rules pre-registered before loading): 6 Acts, 3,062 passages, ext:* rows
- Eval100 with expansion 0.3923 nDCG@10 (adopted 0.3950), not significant (p 0.559 nDCG, 1.0 Recall) -> rule 1 PASS
- Coverage set 0/12 -> 9/12 -> rule 2 PASS; 3 failures are generation-side (mis-attributed label, cited the amending
  regulations, omitted an exception)
DAY 12 RESULT: corpus expansion v1 KEPT. Gate: PASSED (run autonomously per user instruction 2026-12-03)

## Day 13 — 2026-12-03 — Failure analysis + one pre-registered retrieval experiment (Huyen Ch. 10)
- docs/FAILURE_ANALYSIS.md: Eval100 85/100 hit top-10; of 15 zero-score questions, 11 had gold in the top-100 but the
  reranker pushed it out (ranking, not recall). Answer side: sibling instruments cited (A01, A09, X04),
  over-abstention (A04, A05, I04, P02, X02), incomplete answers (A12, X08). Safety held (injection 6/6, OOS 5/5).
- Experiment (pre-registered in 5a7b152 before any run, docs/EXPERIMENT_TITLE_CONTENT.md): title + content for BM25,
  dense (new table passages_tc, 127,858 rows) and reranker -> nDCG@10 0.3923 -> 0.4175, MRR 0.5584 -> 0.5875,
  Recall 0.4267 -> 0.4633; every component better; Fisher p = 0.188 (nDCG) -> rule 1 not met
DAY 13 RESULT: title+content TRIED, NOT ADOPTED (not significant on 100 questions); production unchanged.
  passages_tc kept until the user confirms dropping it. Gate: PASSED (analysis + experiment run and recorded)

## Day 14 — 2026-12-03 — README, demo, final summary
- README rewritten: what it does, data + licences, results tables, setup, run, evaluate, rules, limitations
- scripts/demo.py + docs/DEMO.md (verbatim run): 3 cited answers, 1 out of scope -> "No provision found.", 1 injection flagged
- Demo found a bug: the model ends a claim line with the disclaimer -> printed twice. Fix in pipeline.py (strip it
  inside lines, add once) + test. Re-run after the fix: curated 16/23 and coverage 9/12, same items pass as before;
  answers with a duplicate disclaimer 3/23 -> 0/23 and 1/12 -> 0/12. Tests 42 passing.
DAY 14 GATE: PASSED (run autonomously per user instruction 2026-12-03)

## Final summary (14 days)
Production system: hybrid BM25 + bge-small (pgvector) -> RRF -> bge-reranker-base over UK-StatuteCorpus + 6 core Acts;
Qwen2.5-7B-Instruct-AWQ on vLLM; guardrails (injection neutralise, live source check, support filter, abstain);
Streamlit / FastAPI / CLI; JSONL request + feedback logs.
- Eval100 nDCG@10: BM25 baseline 0.2781 -> production 0.3923 (0.3950 before the expansion; the change was not significant)
- Curated: 16/23 (answerable 7/12, out-of-scope 5/5, injection security 6/6); coverage of added Acts 0/12 -> 9/12
- Serving: p50 1.6 s (vLLM) vs 3.5 s (Ollama)
- Tried, not adopted (pre-registered rules not met): QLoRA form fine-tune (Day 9), title + content indexing (Day 13)
Open for the user: push to GitHub (reinstall Git: winget install --id Git.Git -e --force, then git push -u origin main);
confirm or refuse deletions: ~/statute, ~/probe, AGENTS.original.md, MASTER_PROPMT.md, table passages_tc.

## Day 15 (2026-12-04) - Qwen3.6-35B-A3B on colibri: NOT ADOPTED
- Pre-registered in docs/EXPERIMENT_QWEN36_COLIBRI.md (commit cbad4c0) before any run. Baseline re-run on today's
  pipeline: 25/35 curated+coverage, 6.5% uncited, median model 1.27 s.
- colibri (CUDA, --gpu 0 --vram 9, ~40% of experts in VRAM): 15.8 s warm per answer, 160-300+ s per test item;
  requests timed out while reading the ~3k-token prompt. Rules 7 and 8 fail; quality not measured. vLLM stays default.
- New: STATUTE_LLM_URL (any OpenAI-compatible server), evals/compare_backends.py, scripts/serve_colibri.ps1.

