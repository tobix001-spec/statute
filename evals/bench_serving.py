"""Day 10: serving benchmark — Ollama vs vLLM on the SAME 40 real Statute prompts (Huyen Ch. 9).

Per request: TTFT (time to first token), TPOT (time per output token after the first), latency, output tokens.
Per run: throughput (output tokens/s across all users), GPU memory and power (sampled with nvidia-smi).
Only one server fits on the 12 GB GPU at a time, so run once per server:
  python evals/bench_serving.py vllm      (vLLM serving on 127.0.0.1:8100)
  python evals/bench_serving.py ollama    (Ollama on localhost:11434; stop vLLM first)
"""
import json, statistics, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

from statute.prompting import build_messages

SERVER = sys.argv[1]
CONCURRENCY = [1, 4, 8]                 # simultaneous users
MAX_TOKENS, NUM_CTX = 400, 8192         # same limits Statute uses
OUT = Path(f"evals/serving/{SERVER}.json")

# 40 real prompts: the Day 9 baseline re-run saved the exact question + passages the model saw.
rows = [json.loads(l) for f in ("day7_pipeline_base_rerun", "day7_fresh_pipeline_base_rerun")
        for l in Path(f"evals/answers/{f}.jsonl").open(encoding="utf-8")]
prompts = [build_messages(r["clean_question"], r["passage_texts"]) for r in rows if r.get("passage_texts")]


def stream_ollama(client: httpx.Client, messages: list[dict]) -> tuple[float | None, int]:
    t0, ttft, n = time.perf_counter(), None, 0
    body = {"model": "qwen2.5:7b", "messages": messages, "stream": True,
            "options": {"temperature": 0, "num_ctx": NUM_CTX, "num_predict": MAX_TOKENS}}
    with client.stream("POST", "http://localhost:11434/api/chat", json=body) as r:
        for line in r.iter_lines():
            if not line:
                continue
            chunk = json.loads(line)
            if ttft is None and chunk.get("message", {}).get("content"):
                ttft = time.perf_counter() - t0
            if chunk.get("done"):
                n = chunk["eval_count"]                       # server's own count of generated tokens
    return ttft, n


def stream_vllm(client: httpx.Client, messages: list[dict]) -> tuple[float | None, int]:
    t0, ttft, n = time.perf_counter(), None, 0
    body = {"model": "qwen2.5-7b-awq", "messages": messages, "stream": True, "temperature": 0,
            "max_tokens": MAX_TOKENS, "stream_options": {"include_usage": True}}
    with client.stream("POST", "http://127.0.0.1:8100/v1/chat/completions", json=body) as r:
        for line in r.iter_lines():                           # Server-Sent Events: "data: {...}" lines
            if not line.startswith("data: ") or line == "data: [DONE]":
                continue
            chunk = json.loads(line[6:])
            if ttft is None and chunk["choices"] and chunk["choices"][0]["delta"].get("content"):
                ttft = time.perf_counter() - t0
            if chunk.get("usage"):
                n = chunk["usage"]["completion_tokens"]
    return ttft, n


STREAM = {"ollama": stream_ollama, "vllm": stream_vllm}[SERVER]


def one(messages: list[dict]) -> dict:
    with httpx.Client(timeout=600) as client:
        t0 = time.perf_counter()
        ttft, n = STREAM(client, messages)
        total = time.perf_counter() - t0
    return {"ttft": ttft, "latency": total, "tokens": n,
            "tpot": (total - ttft) / (n - 1) if ttft is not None and n > 1 else None}


class GpuSampler(threading.Thread):
    """Reads GPU memory (MiB) and power (W) every 0.5 s while a run is going."""
    def __init__(self):
        super().__init__(daemon=True)
        self.samples, self.stop = [], threading.Event()

    def run(self):
        while not self.stop.is_set():
            out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,power.draw", "--format=csv,noheader,nounits"],
                                 capture_output=True, text=True).stdout.strip().split(",")
            self.samples.append((float(out[0]), float(out[1])))
            time.sleep(0.5)


def p(values: list[float], q: float) -> float:
    v = sorted(values)
    return v[min(len(v) - 1, int(q * len(v)))]


one(prompts[0])                                               # warm-up: load model, fill prefix cache; not timed
idle = GpuSampler(); idle.start(); time.sleep(5); idle.stop.set(); idle.join()
idle_w = statistics.mean(w for _, w in idle.samples)
results = {"server": SERVER, "prompts": len(prompts), "max_tokens": MAX_TOKENS, "idle_watts": idle_w, "runs": []}
print(f"{SERVER}: {len(prompts)} prompts, idle GPU power {idle_w:.0f} W")
for c in CONCURRENCY:
    gpu = GpuSampler(); gpu.start()
    t0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=c) as pool:
        reqs = list(pool.map(one, prompts))
    wall = time.perf_counter() - t0
    gpu.stop.set(); gpu.join()
    tok = sum(r["tokens"] for r in reqs)
    avg_w = statistics.mean(w for _, w in gpu.samples)
    run = {"concurrency": c, "wall_s": wall, "output_tokens": tok, "throughput_tok_s": tok / wall,
           "ttft_p50": p([r["ttft"] for r in reqs], .5), "ttft_p90": p([r["ttft"] for r in reqs], .9),
           "tpot_p50_ms": 1000 * p([r["tpot"] for r in reqs if r["tpot"]], .5),
           "latency_p50": p([r["latency"] for r in reqs], .5), "latency_p90": p([r["latency"] for r in reqs], .9),
           "vram_peak_mib": max(m for m, _ in gpu.samples), "avg_watts": avg_w,
           "wh_per_1k_answers": avg_w * wall / 3600 / len(reqs) * 1000}
    results["runs"].append(run)
    print(f"  c={c}: {run['throughput_tok_s']:6.1f} tok/s | TTFT p50 {run['ttft_p50']:.2f}s p90 {run['ttft_p90']:.2f}s | "
          f"TPOT p50 {run['tpot_p50_ms']:.1f} ms | latency p50 {run['latency_p50']:.1f}s p90 {run['latency_p90']:.1f}s | "
          f"VRAM {run['vram_peak_mib']:.0f} MiB | {avg_w:.0f} W | {run['wh_per_1k_answers']:.0f} Wh/1k answers")
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(results, indent=2), encoding="utf-8")
print("wrote", OUT)
