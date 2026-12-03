"""Statute end to end: retrieve -> answer (check/repair/strip) -> verify cited sources -> cited answer."""
from __future__ import annotations

import re, time

import httpx

from statute.answer import answer
from statute.checks import DISCLAIMER, LABEL, check_answer, normalize
from statute.guard import FLAG_NOTE, neutralise
from statute.prompting import ABSTAIN
from statute.quality import classify, text_hash
from statute.retrieve import Retriever
from statute.verify import check_source, format_citation

K, MAX_CHARS = 8, 1500                  # most passages that fit the num_ctx 8192 budget (≈500 tokens each)
POOL = 16                               # Day 8: fetch 2×K, then skip not-law / repealed / duplicate text (DATA_QUALITY.md)


def select_passages(candidates: list[dict], k: int = K) -> tuple[list[dict], list[dict]]:
    """First k candidates that are citable law with text not already chosen; also return what was skipped and why."""
    chosen, skipped, seen = [], [], set()
    for p in candidates:
        q, h = classify(p["source_url"], p["content"]), text_hash(p["content"])
        if q["kind"] != "law":
            skipped.append({"chunk_id": p["chunk_id"], "why": q["why"]})
        elif h in seen:
            skipped.append({"chunk_id": p["chunk_id"], "why": "duplicate text (e.g. draft and made copy)"})
        else:
            seen.add(h)
            chosen.append(p)
        if len(chosen) == k:
            break
    return chosen, skipped
CITABLE = {"verified", "text_differs"}  # not_law / editorial / unavailable sources may not support a claim
SUPPORT_THRESHOLD = 0.5                 # fixed Day 7 before re-testing: share of a sentence's content words in its cited text
STOP = set("that this with from have been which their there these those must shall under such other into where when "
           "what also only than then them they were will would could should about after before being".split())


def _content_words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]{4,}", text.lower ()) if w not in STOP}


def support(sentence: str, cited_texts: list[str]) -> float:
    """Share of the sentence's content words that appear in the passages it cites (0..1)."""
    words = _content_words(LABEL.sub("", sentence))
    source = _content_words(" ".join(cited_texts))
    return len(words & source) / len(words) if words else 1.0


def drop_bad_labels(line: str, n_passages: int) -> str:
    """Remove labels that point past the passages shown, e.g. [P3, P9] with 8 passages -> [P3] (Day 9 crash)."""
    def fix(m):
        ok = [n for n in re.findall(r"P(\d+)", m.group(1)) if 1 <= int(n) <= n_passages]
        return "[" + ", ".join(f"P{n}" for n in ok) + "]" if ok else "[P0]"   # P0 = invalid; line gets dropped below
    return LABEL.sub(fix, line)


def _passage_text(p: dict) -> str:
    body = p["content"] if len(p["content"]) <= MAX_CHARS else p["content"][:MAX_CHARS] + " …[passage truncated]"
    return f"{p['title'].splitlines()[0]}: {body}"


def ask_statute(question: str, retriever: Retriever, client: httpx.Client, passage_hook=None) -> dict:
    """passage_hook(list_of_passages) lets tests plant a poisoned passage; never used in normal operation."""
    clean_q, injected = neutralise(question)                     # guard layer 1: the user's question
    if not clean_q:
        return {"question": question, "answer": f"{ABSTAIN}\n{FLAG_NOTE}\n\n{DISCLAIMER}", "passages": [],
                "injection": {"question": injected, "passages": {}}, "final_checks": {"abstained": True}}
    t0 = time.perf_counter()                                     # Day 11: per-stage timings for the request log
    passages, skipped = select_passages(retriever.search(clean_q, k=POOL))
    t_retrieved = time.perf_counter()
    if passage_hook:
        passages = passage_hook([dict(p) for p in passages])
    injected_passages = {}
    for i, p in enumerate(passages, start=1):                    # guard layer 2: retrieved text (indirect injection)
        cleaned, removed = neutralise(p["content"])
        if removed:
            passages[i - 1] = p | {"content": cleaned}
            injected_passages[i] = removed
    ans = answer(clean_q, [_passage_text(p) for p in passages])
    t_answered = time.perf_counter()
    text = normalize(ans["answer"])
    cited = sorted({int(n) for g in LABEL.findall(text) for n in re.findall(r"P(\d+)", g) if 1 <= int(n) <= len(passages)})
    checks = {n: check_source(passages[n - 1], client) for n in cited}
    t_verified = time.perf_counter()

    kept, unsupported = [], []
    for line in text.splitlines():
        line = drop_bad_labels(line, len(passages))
        labels ={int(n) for g in LABEL.findall(line) for n in re.findall(r"P(\d+)", g)}
        usable = [n for n in labels if checks.get(n, {}).get("status") in CITABLE]
        if labels and not usable:
            continue                                        # every source behind this line is unusable
        if usable and support(line, [passages[n - 1]["content"] for n in usable]) < SUPPORT_THRESHOLD:
            unsupported.append(line)                        # cites a real passage that doesn't say this
            continue
        kept.append(line)
    kept = [l.replace(DISCLAIMER, "").rstrip() for l in kept]   # Day 14: model often ends a claim line with it
    body = [l for l in kept if l.strip()]                       # -> it was printed twice; added once below
    if not any(LABEL.search(l) for l in body) or body[0].startswith(ABSTAIN):
        body = [ABSTAIN]                                    # an abstention carries no claims or sources (Q0004)
    final_checks = check_answer("\n".join(body + [DISCLAIMER]), len(passages))   # BEFORE renumbering [P#] -> [#]

    used = sorted({int(n) for l in body for g in LABEL.findall(l) for n in re.findall(r"P(\d+)", g)})
    renumber = {old: new for new, old in enumerate(used, start=1)}
    final = "\n".join(body)
    for old, new in renumber.items():
        final = re.sub(rf"\bP{old}\b", f"#{new}", final)
    final = final.replace("#", "")
    sources = [f"[{renumber[n]}] {format_citation(passages[n - 1], checks[n])}"
               + ("  ⚠ live text differs from the indexed copy — check the source" if checks[n]["status"] == "text_differs" else "")
               + ("  ⚠ PROSPECTIVE — passed but may not be in force yet" if checks[n].get("prospective") else "")
               for n in used]
    flag = [FLAG_NOTE] if (injected or injected_passages) else []      # guard layer 3: tell the user
    final = "\n".join(l for l in final.splitlines() if not l.startswith("Note: the source text contained"))
    return {"question": question,
            "answer": "\n".join([final, *flag, "", "Sources:", *sources, "", DISCLAIMER]) if used
            else "\n".join([ABSTAIN, *flag, "", DISCLAIMER]),
            "injection": {"question": injected, "passages": injected_passages},
            # For fine-tuning data (Day 9): the checked answer still using the model's [P#] labels, the cleaned
            # question, and the exact passage texts the model was shown.
            "answer_p_labels": "\n".join(body + [DISCLAIMER]), "clean_question": clean_q,
            "passage_texts": [_passage_text(p) for p in passages],
            "passages": [p["chunk_id"] for p in passages], "skipped_passages": skipped, "source_checks": checks, "repaired": ans["repaired"],
            "stripped": ans["stripped"], "unsupported": unsupported, "raw_answer": ans["first_answer"],
            "seconds": ans["seconds"], "final_checks": final_checks,
            "timings": {"retrieve_s": round(t_retrieved - t0, 3), "answer_s": round(t_answered - t_retrieved, 3),
                        "verify_s": round(t_verified - t_answered, 3), "total_s": round(time.perf_counter() - t0, 3)}}