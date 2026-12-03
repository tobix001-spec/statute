"""Ask Statute from the terminal:  python -m statute.cli "What does section 1 of the X Act 2021 require?"

Needs vLLM running (scripts/serve_vllm.sh) or STATUTE_BACKEND=ollama with Ollama running. Every answer is logged.
"""
import sys

import httpx

from statute.logs import LOG_DIR, log_request
from statute.pipeline import ask_statute
from statute.retrieve import Retriever


def main() -> None:
    question = " ".join(sys.argv[1:]).strip()
    if not question:
        sys.exit('usage: python -m statute.cli "your question"')
    client = httpx.Client(headers={"User-Agent": "statute-research-client/0.1"}, timeout=120, follow_redirects=True)
    res = ask_statute(question, Retriever(), client)
    rid = log_request(res, source="cli")
    t = res.get("timings", {})
    print(res["answer"])
    print(f"\n[request {rid} | retrieve {t.get('retrieve_s', 0):.1f}s, answer {t.get('answer_s', 0):.1f}s, "
          f"verify {t.get('verify_s', 0):.1f}s, total {t.get('total_s', 0):.1f}s | log: {LOG_DIR}]")


if __name__ == "__main__":
    main()
