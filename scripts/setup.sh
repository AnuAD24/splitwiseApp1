#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

echo "==> Backend deps"
cd "$ROOT/backend"
python3 -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate
pip install -r requirements.txt

echo "Done. Start Postgres, then:"
echo "  cd backend && source .venv/bin/activate"
echo "  python scripts/seed.py"
echo "  uvicorn app.main:app --reload --host 0.0.0.0 --port 8000"
echo "Open http://localhost:8000"
