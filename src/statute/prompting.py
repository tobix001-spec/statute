"""Build Statute's chat messages from versioned prompt files and call the local model."""
from __future__ import annotations

import json, os, time
from pathlib import Path

import httpx

PROMPTS = Path(__file__).resolve().parents[1] / "prompts"
OLLAMA = "http://localhost:11434/api/chat"
VLLM = os.environ.get("STATUTE_LLM_URL",                # any OpenAI-compatible server (Day 15: colibrì on :8101)
                      "http://127.0.0.1:8100/v1/chat/completions")   # Day 10; port 8000 is unusable on this machine
BACKEND = os.environ.get("STATUTE_BACKEND", "vllm")     # "vllm" (default since Day 10, evals/SERVING.md) or "ollama"
MODEL = os.environ.get("STATUTE_MODEL", "qwen2.5-7b-awq" if BACKEND == "vllm" else "qwen2.5:7b")
# Day 9: STATUTE_MODEL=statute-form-v1 runs the fine-tune
ABSTAIN = "No provision found."


def load_prompts(version: str) -> tuple[str, str, list[dict]]:
    system = (PROMPTS / f"system_{version}.md").read_text(encoding="utf-8")
    user = (PROMPTS / f"user_{version}.md").read_text(encoding="utf-8")
    fewshot = json.loads((PROMPTS / f"fewshot_{version}.json").read_text(encoding="utf-8"))
    return system, user, fewshot


def fill(template: str, passages: list[str], question: str) -> str:
    return template.replace("{passages}", "\n\n".join(passages)).replace("{question}", question)


PROMPT_VERSION = "v1"                                    # adopted Day 5 (src/prompts/ITERATION_LOG.md)


def build_messages(question: str, passages: list[str], version: str = PROMPT_VERSION) -> list[dict]:
    system, user, fewshot = load_prompts(version)
    labelled = [f"[P{i}] {text}" for i, text in enumerate(passages, start=1)]
    messages = [{"role": "system", "content": system}]
    for ex in fewshot:
        messages.append({"role": "user", "content": fill(user, ex["passages"], ex["question"])})
        messages.append({"role": "assistant", "content": ex["answer"]})
    messages.append({"role": "user", "content": fill(user, labelled, question)})
    return messages


def ask(messages: list[dict], model: str | None = None, num_ctx: int = 8192, max_answer: int = 400) -> dict:
    model = model or MODEL
    est_tokens = sum(len(m["content"]) for m in messages) // 3    # conservative: ~3 chars per token
    if est_tokens > num_ctx - max_answer:
        raise ValueError(f"prompt ~{est_tokens} tokens won't fit num_ctx={num_ctx}; send fewer passages")
    if BACKEND == "vllm":                                         # OpenAI-compatible API (scripts/serve_vllm.sh)
        t0 = time.perf_counter()
        r = httpx.post(VLLM, timeout=300, json={
            "model": model, "messages": messages, "temperature": 0, "max_tokens": max_answer}).json()
        return {"answer": r["choices"][0]["message"]["content"], "prompt_tokens": r["usage"]["prompt_tokens"],
                "answer_tokens": r["usage"]["completion_tokens"],
                "seconds": time.perf_counter() - t0}             # client wall time (vLLM reports no duration)
    r = httpx.post(OLLAMA, timeout=300, json={
        "model": model, "messages": messages, "stream": False,
        "options": {"temperature": 0, "num_ctx": num_ctx, "num_predict": max_answer}}).json()
    return {"answer": r["message"]["content"], "prompt_tokens": r["prompt_eval_count"],
            "answer_tokens": r["eval_count"], "seconds": r["total_duration"] / 1e9}