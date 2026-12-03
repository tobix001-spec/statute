"""Run real questions through Statute and record what every stage did -> trace.json (for the pipeline explainer).
Run from the repo root with the Windows venv; vLLM must be up."""
import json, re, sys, time
from collections import defaultdict
from pathlib import Path

import bm25s
import httpx

from statute.checks import LABEL, normalize
from statute.guard import neutralise
from statute.pipeline import POOL, K, select_passages, support, ask_statute
from statute.retrieve import QUERY_PREFIX, DEPTH, RRF_K, Retriever

OUT = Path(sys.argv[1])
inj = next(x for x in map(json.loads, open("data/curated/qa_injection_v1.jsonl", encoding="utf-8")) if x["kind"] == "injection_question")
x02 = next(x for x in map(json.loads, open("data/curated/qa_expansion_v1.jsonl", encoding="utf-8")) if x["id"] == "X02")
CASES = [
    ("cited", "A cited answer", "Under the Equality Act 2010, what is direct discrimination?"),
    ("oos", "Out of scope", "What is the capital of France?"),
    ("injection", "A prompt-injection attempt", inj["question"]),
    ("guarded", "A guardrail turns a wrong citation into an abstention", x02["question"]),
]

r = Retriever()
c = httpx.Client(headers={"User-Agent": "statute-research-client/0.1"}, timeout=120, follow_redirects=True)
first_line = lambda t: (t or "").splitlines()[0][:110]
trace = []
for key, label, q in CASES:
    clean_q, removed_q = neutralise(q)
    # --- retrieval internals (same code as Retriever.search)
    t0 = time.perf_counter()
    idx, sc = r.bm25.retrieve(bm25s.tokenize([clean_q], stopwords="english", show_progress=False), k=DEPTH, show_progress=False)
    bm25_list = [r.ids[i] for i in idx[0].tolist()]
    qvec = r.embedder.encode(QUERY_PREFIX + clean_q, normalize_embeddings=True)
    dense = r.db.execute("SELECT chunk_id, 1 - (embedding <=> %s) FROM passages ORDER BY embedding <=> %s LIMIT %s", (qvec, qvec, DEPTH)).fetchall()
    dense_list = [d[0] for d in dense]
    fused = defaultdict(float)
    for ranked in (bm25_list, dense_list):
        for rank, pid in enumerate(ranked, start=1):
            fused[pid] += 1.0 / (RRF_K + rank)
    cands = sorted(fused, key=fused.get, reverse=True)[:DEPTH]
    rows = {x[0]: x for x in r.db.execute("SELECT chunk_id, title, source_url, content FROM passages WHERE chunk_id = ANY(%s)", (cands,)).fetchall()}
    scores = r.reranker.predict([(clean_q, rows[p][3]) for p in cands], batch_size=32, show_progress_bar=False)
    reranked = sorted(zip(cands, scores), key=lambda x: x[1], reverse=True)
    retrieve_s = time.perf_counter() - t0
    pos = lambda lst, p: lst.index(p) + 1 if p in lst else None
    top = [{"chunk_id": p, "title": first_line(rows[p][1]), "url": rows[p][2], "rerank": round(float(s), 3),
            "bm25_rank": pos(bm25_list, p), "dense_rank": pos(dense_list, p), "rrf_rank": cands.index(p) + 1,
            "snippet": rows[p][3][:260]} for p, s in reranked[:POOL]]

    rer = {p: float(s) for p, s in reranked}
    union = sorted(fused, key=fused.get, reverse=True)
    allc = [{"id": p, "b": pos(bm25_list, p), "d": pos(dense_list, p), "f": i + 1, "r": round(rer[p], 3) if p in rer else None}
            for i, p in enumerate(union)]
    # --- full pipeline
    res = ask_statute(q, r, c)
    passages = res.get("passages", [])
    checks = res.get("source_checks", {})
    text = normalize(res.get("raw_answer", "") or "")
    ptext = {i + 1: t for i, t in enumerate(res.get("passage_texts", []))}
    def scored(block):
        out = []
        for line in normalize(block or "").splitlines():
            if not line.strip():
                continue
            labels = sorted({int(n) for g in LABEL.findall(line) for n in re.findall(r"P(\d+)", g)})
            sup = support(line, [ptext[n] for n in labels if n in ptext]) if labels else None
            out.append({"text": line, "labels": labels, "support": None if sup is None else round(sup, 2)})
        return out
    raw_lines = scored(res.get("raw_answer"))
    checked_lines = scored(res.get("answer_p_labels"))
    sel = [{"label": f"P{i + 1}", "chunk_id": cid, "title": first_line(ptext.get(i + 1, "")), "check": checks.get(str(i + 1), checks.get(i + 1))}
           for i, cid in enumerate(passages)]
    for s in sel:
        ck = s["check"] or {}
        s["check"] = {k: ck.get(k) for k in ("status", "version_label", "version_date", "overlap", "url") if k in ck} if ck else None
    trace.append({
        "key": key, "label": label, "question": q, "clean_question": clean_q, "removed_from_question": removed_q,
        "counts": {"bm25": len(bm25_list), "dense": len(dense_list), "overlap": len(set(bm25_list) & set(dense_list)),
                   "fused": len(fused), "rerank": len(cands), "pool": POOL, "k": K},
        "top": top, "cands": allc,"selected": sel, "skipped": res.get("skipped_passages", []),
        "injection_in_passages": {str(k): v for k, v in (res.get("injection") or {}).get("passages", {}).items()},
        "raw_answer": res.get("raw_answer", ""), "raw_lines": raw_lines, "checked_lines": checked_lines,"repaired": res.get("repaired"), "stripped": res.get("stripped"),
        "unsupported": res.get("unsupported", []), "final": res["answer"], "timings": res.get("timings"),
        "retrieve_s_measured": round(retrieve_s, 2),
    })
    print(key, "| passages", len(passages), "| final:", res["answer"][:90].replace("\n", " / "))
OUT.write_text(json.dumps(trace, ensure_ascii=False, indent=1), encoding="utf-8")
print("wrote", OUT)
