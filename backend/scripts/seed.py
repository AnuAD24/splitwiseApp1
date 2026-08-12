"""Seed demo users, a group, expenses, and a settlement."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from decimal import Decimal

from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password
from app.models import Expense, ExpenseShare, Group, GroupMember, Settlement, SplitType, User
from app.services.balances import compute_shares
from app.schemas import ShareInput


def seed() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.query(User).filter(User.email == "alex@fairshare.app").first():
            print("Seed data already present — skipping.")
            return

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

        trip = Group(
            name="Barcelona Trip",
            description="Long weekend — flights, tapas, and museum days.",
            currency="EUR",
            created_by_id=users[0].id,
        )
        roommates = Group(
            name="Apartment 4B",
            description="Rent-adjacent shared costs.",
            currency="USD",
            created_by_id=users[0].id,
        )
        db.add_all([trip, roommates])
        db.flush()

        for u in users:
            db.add(GroupMember(group_id=trip.id, user_id=u.id, is_admin=(u.id == users[0].id)))
        for u in users[:3]:
            db.add(
                GroupMember(group_id=roommates.id, user_id=u.id, is_admin=(u.id == users[0].id))
            )

        def add_expense(group, payer, description, amount, category, participant_ids, split="equal", shares=None):
            owed = compute_shares(
                Decimal(str(amount)),
                split,
                participant_ids,
                shares or [],
            )
            exp = Expense(
                group_id=group.id,
                paid_by_id=payer.id,
                description=description,
                amount=Decimal(str(amount)),
                split_type=SplitType(split),
                category=category,
            )
            db.add(exp)
            db.flush()
            for uid, amt in owed.items():
                db.add(ExpenseShare(expense_id=exp.id, user_id=uid, owed_amount=amt))
            return exp

        ids = [u.id for u in users]
        add_expense(trip, users[0], "Airbnb — Gothic Quarter", "480.00", "stay", ids)
        add_expense(trip, users[1], "Dinner at Cal Pep", "156.40", "food", ids)
        add_expense(
            trip,
            users[2],
            "Train to Montserrat",
            "64.00",
            "travel",
            ids[:3],
        )
        add_expense(
            trip,
            users[0],
            "Museum tickets",
            "90.00",
            "fun",
            ids,
            split="exact",
            shares=[
                ShareInput(user_id=users[0].id, amount=Decimal("30.00")),
                ShareInput(user_id=users[1].id, amount=Decimal("30.00")),
                ShareInput(user_id=users[2].id, amount=Decimal("15.00")),
                ShareInput(user_id=users[3].id, amount=Decimal("15.00")),
            ],
        )

        room_ids = [u.id for u in users[:3]]
        add_expense(roommates, users[1], "Internet — March", "75.00", "utilities", room_ids)
        add_expense(roommates, users[0], "Groceries run", "112.35", "food", room_ids)
        add_expense(
            roommates,
            users[2],
            "Cleaning supplies",
            "42.00",
            "home",
            room_ids,
            split="shares",
            shares=[
                ShareInput(user_id=users[0].id, shares=Decimal("2")),
                ShareInput(user_id=users[1].id, shares=Decimal("1")),
                ShareInput(user_id=users[2].id, shares=Decimal("1")),
            ],
        )

        db.add(
            Settlement(
                group_id=trip.id,
                from_user_id=users[3].id,
                to_user_id=users[0].id,
                amount=Decimal("50.00"),
                note="Partial Airbnb",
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
