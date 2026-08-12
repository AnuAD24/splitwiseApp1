"""Seed demo users, friendships, itemized expenses, and a settlement."""

from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password
from app.models import (
    Expense,
    ExpenseItem,
    ExpenseParticipant,
    Friendship,
    ItemSplit,
    Settlement,
    User,
)
from app.services.balances import compute_participant_owes


def seed() -> None:
    # Fresh schema for the friends/itemized model
    from sqlalchemy import text

    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
        conn.execute(text("GRANT ALL ON SCHEMA public TO fairshare"))
        conn.execute(text("GRANT ALL ON SCHEMA public TO public"))
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        users = [
            User(
                email="alex@fairshare.app",
                name="Alex Rivera",
                password_hash=hash_password("password123"),
                avatar_color="#2A9D8F",
            ),
            User(
                email="jordan@fairshare.app",
                name="Jordan Lee",
                password_hash=hash_password("password123"),
                avatar_color="#E76F51",
            ),
            User(
                email="sam@fairshare.app",
                name="Sam Okonkwo",
                password_hash=hash_password("password123"),
                avatar_color="#457B9D",
            ),
            User(
                email="riley@fairshare.app",
                name="Riley Chen",
                password_hash=hash_password("password123"),
                avatar_color="#E9C46A",
            ),
        ]
        db.add_all(users)
        db.flush()

        # Everyone is friends with everyone
        for a in users:
            for b in users:
                if a.id != b.id:
                    db.add(Friendship(user_id=a.id, friend_id=b.id))

        def add_bill(title, payer, participants, items, tax="0.00", notes=None):
            pids = [u.id for u in participants]
            item_payload = [
                {
                    "amount": Decimal(str(it["amount"])),
                    "split": it["split"],
                    "assigned_user_id": it.get("assigned_user_id"),
                }
                for it in items
            ]
            owes = compute_participant_owes(pids, item_payload, Decimal(str(tax)))
            exp = Expense(
                title=title,
                paid_by_id=payer.id,
                tax_amount=Decimal(str(tax)),
                notes=notes,
            )
            db.add(exp)
            db.flush()
            for it in items:
                db.add(
                    ExpenseItem(
                        expense_id=exp.id,
                        name=it["name"],
                        amount=Decimal(str(it["amount"])),
                        split=ItemSplit(it["split"]),
                        assigned_user_id=it.get("assigned_user_id"),
                    )
                )
            for uid, amt in owes.items():
                db.add(ExpenseParticipant(expense_id=exp.id, user_id=uid, owed_amount=amt))
            return exp

        alex, jordan, sam, riley = users

        # Dinner: juice for Alex, shared pasta, tax split
        add_bill(
            "Dinner at Cal Pep",
            alex,
            [alex, jordan, sam],
            [
                {"name": "Fresh juice", "amount": "5.00", "split": "person", "assigned_user_id": alex.id},
                {"name": "Shared paella", "amount": "45.00", "split": "equal"},
                {"name": "Dessert trio", "amount": "18.00", "split": "equal"},
            ],
            tax="6.80",
            notes="Itemized bill example",
        )

        # Coffee run paid by Jordan — latte for Riley, croissants shared
        add_bill(
            "Morning coffee",
            jordan,
            [jordan, alex, riley],
            [
                {"name": "Latte", "amount": "4.50", "split": "person", "assigned_user_id": riley.id},
                {"name": "Croissants (3)", "amount": "9.00", "split": "equal"},
            ],
            tax="1.35",
        )

        # Groceries paid by Sam
        add_bill(
            "Weekend groceries",
            sam,
            [sam, alex, jordan],
            [
                {"name": "Produce", "amount": "32.00", "split": "equal"},
                {"name": "Snacks for Alex", "amount": "7.25", "split": "person", "assigned_user_id": alex.id},
            ],
            tax="3.10",
        )

        db.add(
            Settlement(
                from_user_id=jordan.id,
                to_user_id=alex.id,
                amount=Decimal("10.00"),
                note="Partial dinner",
            )
        )

        db.commit()
        print("Seeded Fairshare demo data.")
        print("  alex@fairshare.app / password123")
        print("  jordan@fairshare.app / password123")
        print("  sam@fairshare.app / password123")
        print("  riley@fairshare.app / password123")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
