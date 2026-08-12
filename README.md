# Fairshare

A clean Splitwise-style expense splitting app: **Python (FastAPI) + HTML/CSS/JS + PostgreSQL**.

## Features

- Email/password auth (JWT)
- Groups with members
- Expenses with **equal**, **exact**, and **shares** splits
- Balance nets + debt simplification
- Settlement recording
- Dashboard across all groups
- Seeded demo data

## Stack

| Layer | Tech |
|-------|------|
| API + UI | FastAPI (serves HTML/CSS/JS static frontend) |
| DB | PostgreSQL 16 |

## Quick start

### 1. Database

PostgreSQL with a `fairshare` database/user (password `fairshare`), or use Docker Compose.

### 2. Run the app

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # if needed
python scripts/seed.py
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Open **http://localhost:8000**

API docs: http://localhost:8000/docs

### Demo accounts

| Email | Password |
|-------|----------|
| alex@fairshare.app | password123 |
| jordan@fairshare.app | password123 |
| sam@fairshare.app | password123 |
| riley@fairshare.app | password123 |

## Docker Compose

```bash
docker compose up --build
```

Then open http://localhost:8000

## Tests

```bash
cd backend
source .venv/bin/activate
pytest -q
```

## Project layout

```
backend/app/          FastAPI API + balance math
backend/app/static/   HTML / CSS / JS UI
backend/scripts/      Seed script
docker-compose.yml    Postgres + API
```
