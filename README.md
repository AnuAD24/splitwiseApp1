# Fairshare

Splitwise-style expense app matching the assignment: **itemized bills**, **dashboard balances**, **friends' expenses**, and **settle up**.

## Stack

- **Python / FastAPI** + **PostgreSQL**
- **HTML / CSS / JS** UI (served by FastAPI)

## Pages

1. **Share expense** — itemized bill (person-assigned items, equal-split items, tax split equally)
2. **Dashboard** — total balance, you owe, due to you, friend lists, your expenses
3. **Friend page** — expenses that friend paid + balance between you
4. **Settle up** (bonus) — record payments to friends you owe

## Run

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python scripts/seed.py
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Open **http://localhost:8000**

### Demo logins

| Email | Password |
|-------|----------|
| alex@fairshare.app | password123 |
| jordan@fairshare.app | password123 |
| sam@fairshare.app | password123 |
| riley@fairshare.app | password123 |

## Itemized bill rules

- **Assigned item** → full amount on that person (e.g. juice → User A)
- **Shared item** → split equally among selected participants
- **Tax** → added to total, split equally among all participants
- Payer paid the bill; others owe their computed share to the payer

## Docker

```bash
docker compose up --build
```
