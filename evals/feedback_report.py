"""Day 12: what users and the logs say about Statute (Huyen Ch. 10, User Feedback).

Joins feedback to requests by request_id. Prints to the terminal only: logs hold raw questions and stay on this PC
(~/statute-artifacts/logs); nothing here is written into the repo.
Usage: python evals/feedback_report.py [--since YYYY-MM-DD]
"""
import json, statistics, sys
from collections import Counter
from pathlib import Path

from statute.logs import LOG_DIR

since = sys.argv[sys.argv.index("--since") + 1] if "--since" in sys.argv else "0000-00-00"


def read(prefix: str) -> list[dict]:
    return [json.loads(l) for f in sorted(LOG_DIR.glob(f"{prefix}-*.jsonl")) if f.stem[len(prefix) + 1:] >= since
            for l in f.open(encoding="utf-8") if l.strip()]


requests = {r["request_id"]: r for r in read("requests")}
feedback = {}
for fb in read("feedback"):                       # latest record per request wins (a "down" may get reasons later)
    prev = feedback.get(fb["request_id"], {})
    feedback[fb["request_id"]] = fb | {"reasons": fb.get("reasons") or prev.get("reasons", []),
                                       "comment": fb.get("comment") or prev.get("comment", "")}
n = len(requests)
if not n:
    sys.exit(f"no request logs in {LOG_DIR}")

# 1. Implicit signals: no user action needed (Huyen: natural-language and behavioural feedback is most of the data).
rate = lambda k: sum(bool(r.get(k)) for r in requests.values()) / n
print(f"Requests {n} ({Counter(r['source'] for r in requests.values())})  logs: {LOG_DIR}")
print(f"  abstained {rate('abstained'):.0%} · injection flagged {rate('injection_flagged'):.0%} · "
      f"repaired {rate('repaired'):.0%} · stripped {rate('stripped'):.0%} · "
      f"unsupported sentence dropped {sum(r['unsupported_dropped'] > 0 for r in requests.values()) / n:.0%}")
total = [r["timings"]["total_s"] for r in requests.values() if r.get("timings")]
if total:
    print(f"  time p50 {statistics.median(total):.1f}s, max {max(total):.1f}s")
statuses = Counter(c["status"] for r in requests.values() for c in r["cited"])
print(f"  cited source statuses: {dict(statuses)}")
print(f"  configs seen: {Counter((r['config']['backend'], r['config']['model'], r['config']['commit']) for r in requests.values())}")

# 2. Explicit feedback.
rated = [fb for rid, fb in feedback.items() if rid in requests]
up = sum(fb["rating"] == "up" for fb in rated)
print(f"\nFeedback on {len(rated)}/{n} answers ({len(rated) / n:.0%}): 👍 {up} · 👎 {len(rated) - up}")
orphans = len(feedback) - len(rated)
if orphans:
    print(f"  ({orphans} feedback records with no matching request — logs from another day or folder)")
print(f"  reasons given: {dict(Counter(x for fb in rated for x in fb['reasons']))}")
up_ab = [requests[fb['request_id']]['abstained'] for fb in rated if fb["rating"] == "up"]
down_ab = [requests[fb['request_id']]['abstained'] for fb in rated if fb["rating"] == "down"]
if up_ab and down_ab:
    print(f"  abstained among 👍 {sum(up_ab) / len(up_ab):.0%} vs among 👎 {sum(down_ab) / len(down_ab):.0%}")

# 3. Every thumbs-down, with what the pipeline did: the to-do list for failure analysis (Day 13).
for fb in (fb for fb in rated if fb["rating"] == "down"):
    r = requests[fb["request_id"]]
    print(f"\n👎 {fb['request_id']}  {r['time_utc']}  [{r['source']}]  reasons: {fb['reasons'] or '-'}")
    print(f"   Q: {r['question'][:160]}")
    print(f"   abstained={r['abstained']} repaired={r['repaired']} stripped={r['stripped']} "
          f"unsupported_dropped={r['unsupported_dropped']} cited={[c['chunk_id'].split('#')[0] for c in r['cited']]}")
    if fb["comment"]:
        print(f"   comment: {fb['comment'][:300]}")
