"""Check that every part of the Statute environment works. Exit code 0 = all OK."""
from __future__ import annotations

import importlib
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
results: list[tuple[str, bool, str]] = []


def check(name: str):
    def deco(fn):
        try:
            results.append((name, True, fn() or ""))
        except Exception as e:  # noqa: BLE001 - report every failure, keep going
            results.append((name, False, f"{type(e).__name__}: {e}"[:200]))
        return fn
    return deco


@check("python 3.12")
def _():
    assert sys.version_info[:2] == (3, 12), sys.version
    return sys.version.split()[0]


@check("packages import")
def _():
    mods = ["httpx", "lxml", "psycopg", "pgvector", "dotenv", "numpy", "tqdm", "ollama", "bm25s",
            "sentence_transformers", "transformers", "pandas", "ranx", "peft", "trl", "accelerate",
            "datasets", "bitsandbytes", "pytest", "statute"]
    for m in mods:
        importlib.import_module(m)
    return f"{len(mods)} modules"


@check("torch + CUDA")
def _():
    import torch
    assert torch.cuda.is_available(), "torch.cuda.is_available() is False"
    x = torch.randn(2048, 2048, device="cuda")
    (x @ x).sum().item()
    return f"torch {torch.__version__}, {torch.cuda.get_device_name(0)}"


@check("bitsandbytes 4-bit on GPU (QLoRA prerequisite)")
def _():
    import bitsandbytes as bnb
    import torch
    lin = bnb.nn.Linear4bit(256, 256, compute_dtype=torch.bfloat16, quant_type="nf4").cuda()
    out = lin(torch.randn(4, 256, device="cuda", dtype=torch.bfloat16))
    assert out.shape == (4, 256)
    return f"bitsandbytes {bnb.__version__}"


@check("postgres + pgvector")
def _():
    import psycopg
    from dotenv import dotenv_values
    env = dotenv_values(REPO / ".env")
    with psycopg.connect(host="127.0.0.1", port=env.get("POSTGRES_PORT", "5432"), user=env["POSTGRES_USER"],
                         password=env["POSTGRES_PASSWORD"], dbname=env["POSTGRES_DB"], connect_timeout=5) as c:
        v = c.execute("SELECT extversion FROM pg_extension WHERE extname='vector'").fetchone()
        assert v, "vector extension missing"
        d = c.execute("SELECT '[1,2,3]'::vector <-> '[1,2,4]'::vector").fetchone()[0]
        assert d == 1
    return f"pgvector {v[0]}"


@check("ollama reachable")
def _():
    import httpx
    hosts = [os.environ.get("OLLAMA_HOST", ""), "http://127.0.0.1:11434"]
    if sys.platform.startswith("linux"):  # WSL fallback: the Windows host is the default gateway
        gw = subprocess.run(["sh", "-c", "ip route show default | awk '{print $3}'"],
                            capture_output=True, text=True).stdout.strip()
        if gw:
            hosts.append(f"http://{gw}:11434")
    errors = []
    for h in filter(None, hosts):
        try:
            tags = httpx.get(f"{h}/api/tags", timeout=3).json()
            return f"{h} -> models: {', '.join(m['name'] for m in tags.get('models', []))}"
        except Exception as e:  # noqa: BLE001
            errors.append(f"{h}: {type(e).__name__}")
    raise RuntimeError("; ".join(errors))


@check("tests")
def _():
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"], cwd=REPO,
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout[-300:]
    return r.stdout.strip().splitlines()[-1]


width = max(len(n) for n, _, _ in results)
for name, ok, info in results:
    print(f"{'OK  ' if ok else 'FAIL'} {name:<{width}}  {info}")
sys.exit(0 if all(ok for _, ok, _ in results) else 1)
