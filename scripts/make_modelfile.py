"""Day 9: Modelfile for the fine-tuned model = the baseline's Modelfile with only FROM changed (run on Windows).

Same chat TEMPLATE, SYSTEM and PARAMETERs as qwen2.5:7b, so the comparison differs in the weights alone.
"""
import re, subprocess
from pathlib import Path

ART = Path(r"C:\Users\himal\statute-artifacts")
WEIGHTS = ART / "statute-form-v1-Q4_K_M.gguf"      # Q4_K_M like the baseline (Ollama's -q has no K-quants)
base = subprocess.run(["ollama", "show", "qwen2.5:7b", "--modelfile"], capture_output=True, text=True,
                      encoding="utf-8", check=True).stdout
base = re.sub(r'\nLICENSE """.*?"""', "", base, flags=re.S)           # licence text is not needed to build
assert WEIGHTS.exists(), f"{WEIGHTS} missing - run scripts/to_gguf.sh first"
lines = [f"FROM {WEIGHTS}" if l.startswith("FROM ") else l for l in base.splitlines()]
out = ART / "Modelfile.statute-form-v1"
out.write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(l for l in lines if l.startswith(("FROM", "SYSTEM", "PARAMETER"))))
print("wrote", out)
