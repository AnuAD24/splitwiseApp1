from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models import Expense, ExpenseItem, ExpenseParticipant, Friendship, ItemSplit, Settlement, User
from app.schemas import (
    DashboardOut,
    ExpenseCreate,
    ExpenseOut,
    FriendAdd,
    FriendBalance,
    FriendPageOut,
    ItemOut,
    ParticipantOut,
    SettlementCreate,
    SettlementOut,
    UserOut,
)
from app.services.balances import ZERO, compute_participant_owes, money, net_friend_balances

router = APIRouter(tags=["fairshare"])


def _are_friends(db: Session, a: int, b: int) -> bool:
    return (
        db.query(Friendship)
        .filter(Friendship.user_id == a, Friendship.friend_id == b)
        .first()
        is not None
    )


def _friend_ids(db: Session, user_id: int) -> list[int]:
    rows = db.query(Friendship.friend_id).filter(Friendship.user_id == user_id).all()
    return [r[0] for r in rows]


def _add_friendship(db: Session, a: int, b: int) -> None:
    if a == b:
        raise HTTPException(status_code=400, detail="Cannot add yourself")
    if not _are_friends(db, a, b):
        db.add(Friendship(user_id=a, friend_id=b))
    if not _are_friends(db, b, a):
        db.add(Friendship(user_id=b, friend_id=a))


def _expense_total(expense: Expense) -> Decimal:
    items_sum = sum((money(i.amount) for i in expense.items), ZERO)
    return money(items_sum + money(expense.tax_amount))


def _serialize_expense(expense: Expense) -> ExpenseOut:
    return ExpenseOut(
        id=expense.id,
        title=expense.title,
        paid_by_id=expense.paid_by_id,
        payer=UserOut.model_validate(expense.payer),
        tax_amount=expense.tax_amount,
        notes=expense.notes,
        created_at=expense.created_at,
        total_amount=_expense_total(expense),
        items=[
            ItemOut(
                id=i.id,
                name=i.name,
                amount=i.amount,
                split=i.split.value if hasattr(i.split, "value") else str(i.split),
                assigned_user_id=i.assigned_user_id,
                assigned_user=UserOut.model_validate(i.assigned_user) if i.assigned_user else None,
            )
            for i in expense.items
        ],
        participants=[
            ParticipantOut(
                user_id=p.user_id,
                user=UserOut.model_validate(p.user),
                owed_amount=p.owed_amount,
            )
            for p in expense.participants
        ],
    )


def _load_expense(db: Session, expense_id: int) -> Expense | None:
    return (
        db.query(Expense)
        .options(
            joinedload(Expense.payer),
            joinedload(Expense.items).joinedload(ExpenseItem.assigned_user),
            joinedload(Expense.participants).joinedload(ExpenseParticipant.user),
        )
        .filter(Expense.id == expense_id)
        .first()
    )


def _all_expense_edges(db: Session) -> list[tuple[int, int, Decimal]]:
    expenses = (
        db.query(Expense)
        .options(joinedload(Expense.participants))
        .all()
    )
    edges: list[tuple[int, int, Decimal]] = []
    for exp in expenses:
        for p in exp.participants:
            if p.user_id == exp.paid_by_id:
                continue
            if money(p.owed_amount) > ZERO:
                edges.append((p.user_id, exp.paid_by_id, money(p.owed_amount)))
    return edges


def _all_settlement_edges(db: Session) -> list[tuple[int, int, Decimal]]:
    settlements = db.query(Settlement).all()
    return [(s.from_user_id, s.to_user_id, money(s.amount)) for s in settlements]


def _balances_for_user(db: Session, user_id: int) -> tuple[Decimal, Decimal, list[FriendBalance], list[FriendBalance]]:
    nets = net_friend_balances(_all_expense_edges(db), _all_settlement_edges(db))
    users = {u.id: u for u in db.query(User).all()}
    you_owe: list[FriendBalance] = []
    owed_to_you: list[FriendBalance] = []
    total_you_owe = ZERO
    total_due = ZERO

    for (debtor, creditor), amount in nets.items():
        if debtor == user_id:
            friend = users.get(creditor)
            if not friend:
                continue
            you_owe.append(
                FriendBalance(friend=UserOut.model_validate(friend), amount=amount, direction="you_owe")
            )
            total_you_owe = money(total_you_owe + amount)
        elif creditor == user_id:
            friend = users.get(debtor)
            if not friend:
                continue
            owed_to_you.append(
                FriendBalance(
                    friend=UserOut.model_validate(friend), amount=amount, direction="owes_you"
                )
            )
            total_due = money(total_due + amount)

    you_owe.sort(key=lambda x: x.amount, reverse=True)
    owed_to_you.sort(key=lambda x: x.amount, reverse=True)
    return total_you_owe, total_due, you_owe, owed_to_you


# ── Friends ──────────────────────────────────────────────────

@router.get("/friends", response_model=list[UserOut])
def list_friends(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[User]:
    ids = _friend_ids(db, user.id)
    if not ids:
        return []
    return db.query(User).filter(User.id.in_(ids)).order_by(User.name).all()


@router.post("/friends", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def add_friend(
    payload: FriendAdd,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    friend = db.query(User).filter(User.email == payload.email.lower()).first()
    if not friend:
        raise HTTPException(status_code=404, detail="No user with that email. They must register first.")
    _add_friendship(db, user.id, friend.id)
    db.commit()
    return friend


# ── Expenses (itemized) ──────────────────────────────────────

@router.post("/expenses", response_model=ExpenseOut, status_code=status.HTTP_201_CREATED)
def create_expense(
    payload: ExpenseCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ExpenseOut:
    participant_ids = list(dict.fromkeys(payload.participant_ids))
    if user.id not in participant_ids:
        participant_ids.append(user.id)
    if payload.paid_by_id not in participant_ids:
        raise HTTPException(status_code=400, detail="Payer must be a participant")

    # Ensure friendships between current user and others (auto-friend on share)
    for pid in participant_ids:
        if pid == user.id:
            continue
        other = db.get(User, pid)
        if not other:
            raise HTTPException(status_code=400, detail=f"Unknown user id {pid}")
        _add_friendship(db, user.id, pid)

    items_payload = [
        {
            "amount": item.amount,
            "split": item.split,
            "assigned_user_id": item.assigned_user_id,
        }
        for item in payload.items
    ]
    try:
        owes = compute_participant_owes(participant_ids, items_payload, payload.tax_amount)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    expense = Expense(
        title=payload.title.strip(),
        paid_by_id=payload.paid_by_id,
        tax_amount=payload.tax_amount,
        notes=payload.notes,
    )
    db.add(expense)
    db.flush()

    for item in payload.items:
        db.add(
            ExpenseItem(
                expense_id=expense.id,
                name=item.name.strip(),
                amount=item.amount,
                split=ItemSplit(item.split),
                assigned_user_id=item.assigned_user_id,
            )
        )

    for uid, amount in owes.items():
        db.add(
            ExpenseParticipant(expense_id=expense.id, user_id=uid, owed_amount=amount)
        )

    db.commit()
    loaded = _load_expense(db, expense.id)
    return _serialize_expense(loaded)  # type: ignore[arg-type]


@router.get("/expenses", response_model=list[ExpenseOut])
def list_my_expenses(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ExpenseOut]:
    """Expenses where I am a participant (my expense activity)."""
    ids = (
        db.query(ExpenseParticipant.expense_id)
        .filter(ExpenseParticipant.user_id == user.id)
        .all()
    )
    expense_ids = [r[0] for r in ids]
    if not expense_ids:
        return []
    expenses = (
        db.query(Expense)
        .options(
            joinedload(Expense.payer),
            joinedload(Expense.items).joinedload(ExpenseItem.assigned_user),
            joinedload(Expense.participants).joinedload(ExpenseParticipant.user),
        )
        .filter(Expense.id.in_(expense_ids))
        .order_by(Expense.created_at.desc())
        .all()
    )
    return [_serialize_expense(e) for e in expenses]


@router.get("/expenses/{expense_id}", response_model=ExpenseOut)
def get_expense(
    expense_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ExpenseOut:
    expense = _load_expense(db, expense_id)
    if not expense:
        raise HTTPException(status_code=404, detail="Expense not found")
    if user.id not in {p.user_id for p in expense.participants}:
        raise HTTPException(status_code=403, detail="Not a participant of this expense")
    return _serialize_expense(expense)


# ── Dashboard ────────────────────────────────────────────────

@router.get("/dashboard", response_model=DashboardOut)
def dashboard(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DashboardOut:
    total_you_owe, total_due, you_owe, owed_to_you = _balances_for_user(db, user.id)
    my_expenses = list_my_expenses(user, db)
    friends = list_friends(user, db)
    return DashboardOut(
        total_balance=money(total_due - total_you_owe),
        total_you_owe=total_you_owe,
        total_due_to_you=total_due,
        you_owe=you_owe,
        owed_to_you=owed_to_you,
        my_expenses=my_expenses,
        friends=[UserOut.model_validate(f) for f in friends],
    )


# ── Friend page ──────────────────────────────────────────────

@router.get("/friends/{friend_id}", response_model=FriendPageOut)
def friend_page(
    friend_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FriendPageOut:
    friend = db.get(User, friend_id)
    if not friend:
        raise HTTPException(status_code=404, detail="Friend not found")
    if not _are_friends(db, user.id, friend_id):
        raise HTTPException(status_code=403, detail="Not friends with this user")

    # Expenses paid by the friend (where current user is also a participant OR all friend's expenses?)
    # Spec: "All the expenses made by him are shown" → expenses where friend is the payer
    expenses = (
        db.query(Expense)
        .options(
            joinedload(Expense.payer),
            joinedload(Expense.items).joinedload(ExpenseItem.assigned_user),
            joinedload(Expense.participants).joinedload(ExpenseParticipant.user),
        )
        .filter(Expense.paid_by_id == friend_id)
        .order_by(Expense.created_at.desc())
        .all()
    )
    # Also include expenses where friend participated and I participated (friend's involvement)
    # Spec says "expenses made by him" → paid_by friend is the main interpretation.
    # Also list "List the expenses of your friend" on dashboard → friend's paid expenses.

    total_you_owe, total_due, you_owe_list, owed_list = _balances_for_user(db, user.id)
    you_owe_amt = next((b.amount for b in you_owe_list if b.friend.id == friend_id), ZERO)
    they_owe = next((b.amount for b in owed_list if b.friend.id == friend_id), ZERO)
    balance = money(they_owe - you_owe_amt)

    settlements = (
        db.query(Settlement)
        .options(joinedload(Settlement.from_user), joinedload(Settlement.to_user))
        .filter(
            ((Settlement.from_user_id == user.id) & (Settlement.to_user_id == friend_id))
            | ((Settlement.from_user_id == friend_id) & (Settlement.to_user_id == user.id))
        )
        .order_by(Settlement.created_at.desc())
        .all()
    )

    return FriendPageOut(
        friend=UserOut.model_validate(friend),
        balance=balance,
        you_owe=you_owe_amt,
        they_owe_you=they_owe,
        expenses=[_serialize_expense(e) for e in expenses],
        settlements=[SettlementOut.model_validate(s) for s in settlements],
    )


# ── Settlements (bonus) ──────────────────────────────────────

@router.post("/settlements", response_model=SettlementOut, status_code=status.HTTP_201_CREATED)
def create_settlement(
    payload: SettlementCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Settlement:
    if payload.to_user_id == user.id:
        raise HTTPException(status_code=400, detail="Cannot settle with yourself")
    if not _are_friends(db, user.id, payload.to_user_id):
        raise HTTPException(status_code=400, detail="You can only settle with friends")

    settlement = Settlement(
        from_user_id=user.id,
        to_user_id=payload.to_user_id,
        amount=payload.amount,
        note=payload.note,
    )
    db.add(settlement)
    db.commit()
    return (
        db.query(Settlement)
        .options(joinedload(Settlement.from_user), joinedload(Settlement.to_user))
        .filter(Settlement.id == settlement.id)
        .first()
    )  # type: ignore[return-value]


@router.get("/settlements", response_model=list[SettlementOut])
def list_settlements(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Settlement]:
    return (
        db.query(Settlement)
        .options(joinedload(Settlement.from_user), joinedload(Settlement.to_user))
        .filter((Settlement.from_user_id == user.id) | (Settlement.to_user_id == user.id))
        .order_by(Settlement.created_at.desc())
        .all()
    )


@router.get("/users/search", response_model=list[UserOut])
def search_users(
    q: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[User]:
    query = q.strip().lower()
    if len(query) < 2:
        return []
    return (
        db.query(User)
        .filter(User.id != user.id)
        .filter((User.email.ilike(f"%{query}%")) | (User.name.ilike(f"%{query}%")))
        .order_by(User.name)
        .limit(20)
        .all()
    )
