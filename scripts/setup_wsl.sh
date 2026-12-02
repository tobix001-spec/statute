#!/usr/bin/env bash
# One-command environment setup for Statute. Run inside WSL2 Ubuntu:
#   bash /mnt/c/Users/himal/OneDrive/Desktop/Project/scripts/setup_wsl.sh
# Safe to re-run. The venv lives in Linux (~/.venvs/statute), never in OneDrive.
set -euo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV="$HOME/.venvs/statute"
export PATH="$HOME/.local/bin:$PATH"

echo "==> C compiler + Python headers (Triton/Liger compile GPU kernels at first use; Day 9)"
command -v gcc >/dev/null && [ -f /usr/include/python3.12/Python.h ] || sudo apt-get install -y build-essential python3.12-dev

echo "==> uv"
command -v uv >/dev/null || curl -LsSf https://astral.sh/uv/install.sh | sh
uv --version

echo "==> Python packages (all groups, from uv.lock) -> $VENV"
cd "$REPO"
export UV_PROJECT_ENVIRONMENT="$VENV" UV_LINK_MODE=copy
uv sync --all-groups

echo "==> link src/ into the venv"
SP=$("$VENV/bin/python" -c "import site; print(site.getsitepackages()[0])")
echo "$REPO/src" > "$SP/statute_src.pth"

echo "==> .env"
if [ ! -f .env ]; then
  sed "s/^POSTGRES_PASSWORD=.*/POSTGRES_PASSWORD=$(openssl rand -hex 16)/" .env.example > .env
  echo "created .env with a random password"
else
  echo ".env exists, left unchanged"
fi

echo "==> database"
docker compose up -d --wait

echo "==> verify"
"$VENV/bin/python" scripts/verify_env.py
