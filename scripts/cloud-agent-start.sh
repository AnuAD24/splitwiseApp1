#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BACKEND="$ROOT/backend"

start_postgres() {
  if sudo pg_isready -q 2>/dev/null; then
    echo "PostgreSQL already running."
    return
  fi

  echo "Starting PostgreSQL..."
  sudo service postgresql start

  for _ in $(seq 1 30); do
    if sudo pg_isready -q; then
      echo "PostgreSQL is ready."
      return
    fi
    sleep 1
  done

  echo "PostgreSQL failed to become ready." >&2
  exit 1
}

ensure_database() {
  if sudo -u postgres psql -tAc "SELECT 1 FROM pg_roles WHERE rolname='fairshare'" | grep -q 1; then
    echo "Database role fairshare already exists."
  else
    echo "Creating database role and database..."
    sudo -u postgres psql -v ON_ERROR_STOP=1 <<'SQL'
CREATE ROLE fairshare WITH LOGIN PASSWORD 'fairshare';
CREATE DATABASE fairshare OWNER fairshare;
GRANT ALL PRIVILEGES ON DATABASE fairshare TO fairshare;
SQL
  fi
}

seed_if_empty() {
  cd "$BACKEND"
  # shellcheck disable=SC1091
  source .venv/bin/activate

  local user_count
  user_count="$(python - <<'PY'
from sqlalchemy import create_engine, text
from app.core.config import get_settings

engine = create_engine(get_settings().database_url)
try:
    with engine.connect() as conn:
        print(conn.execute(text("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='public' AND table_name='users'")).scalar() or 0)
except Exception:
    print(0)
PY
)"

  if [[ "${user_count:-0}" == "0" ]]; then
    echo "Seeding demo data..."
    python scripts/seed.py
  else
    echo "Database already seeded."
  fi
}

start_postgres
ensure_database
seed_if_empty

echo "Fairshare runtime services are ready."
