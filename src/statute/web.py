"""Day 11: Statute web UI — a small local web server around the same pipeline the CLI uses.

Run (Windows, project folder; vLLM must be running):
  C:\\Users\\himal\\.venvs\\statute-win\\Scripts\\python.exe -m uvicorn statute.web:app --host 127.0.0.1 --port 8200
then open http://127.0.0.1:8200 . Listens on this machine only.
"""
import threading
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from statute.logs import log_request
from statute.pipeline import ask_statute
from statute.retrieve import Retriever

STATE: dict = {}
LOCK = threading.Lock()          # one question at a time: the retriever's DB connection and GPU models are shared


@asynccontextmanager
async def lifespan(app: FastAPI):
    STATE["retriever"] = Retriever()                           # load BM25, embedder, reranker ONCE, not per request
    STATE["client"] = httpx.Client(headers={"User-Agent": "statute-research-client/0.1"}, timeout=120,
                                   follow_redirects=True)
    yield
    STATE["client"].close()


app = FastAPI(title="Statute", lifespan=lifespan)


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=1000)        # rejects empty and very long input (HTTP 422)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.post("/api/ask")
def ask(q: Question) -> dict:                                  # plain `def`: FastAPI runs it in a worker thread
    with LOCK:
        res = ask_statute(q.question, STATE["retriever"], STATE["client"])
    rid = log_request(res, source="web")
    return {"request_id": rid, "answer": res["answer"], "timings": res.get("timings", {}),
            "abstained": bool(res.get("final_checks", {}).get("abstained")),
            "injection_flagged": bool(res["injection"]["question"] or res["injection"]["passages"])}
