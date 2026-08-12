from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, require_group_member
from app.core.database import get_db
from app.models import Expense, ExpenseShare, Group, GroupMember, Settlement, SplitType, User
from app.schemas import ExpenseCreate, ExpenseOut, ExpenseUpdate
from app.services.balances import compute_shares

router = APIRouter(tags=["expenses"])


def _member_ids(db: Session, group_id: int) -> set[int]:
    rows = db.query(GroupMember.user_id).filter(GroupMember.group_id == group_id).all()
    return {r[0] for r in rows}


def _load_expense(db: Session, expense_id: int) -> Expense | None:
    return (
        db.query(Expense)
        .options(
            joinedload(Expense.payer),
            joinedload(Expense.shares).joinedload(ExpenseShare.user),
        )
        .filter(Expense.id == expense_id)
        .first()
    )


def _apply_shares(expense: Expense, owed: dict[int, Decimal], share_meta: dict[int, Decimal | None]) -> None:
    expense.shares.clear()
    for uid, amount in owed.items():
        expense.shares.append(
            ExpenseShare(user_id=uid, owed_amount=amount, share_value=share_meta.get(uid))
        )


@router.get("/groups/{group_id}/expenses", response_model=list[ExpenseOut])
def list_expenses(
    group: Group = Depends(require_group_member),
    db: Session = Depends(get_db),
) -> list[Expense]:
    expenses = (
        db.query(Expense)
        .options(
            joinedload(Expense.payer),
            joinedload(Expense.shares).joinedload(ExpenseShare.user),
        )
        .filter(Expense.group_id == group.id)
        .order_by(Expense.expense_date.desc(), Expense.id.desc())
        .all()
    )
    return expenses


@router.post(
    "/groups/{group_id}/expenses",
    response_model=ExpenseOut,
    status_code=status.HTTP_201_CREATED,
)
def create_expense(
    payload: ExpenseCreate,
    group: Group = Depends(require_group_member),
    db: Session = Depends(get_db),
) -> Expense:
    members = _member_ids(db, group.id)
    if payload.paid_by_id not in members:
        raise HTTPException(status_code=400, detail="Payer must be a group member")

    participants = payload.participant_ids or [s.user_id for s in payload.shares] or list(members)
    if not set(participants).issubset(members):
        raise HTTPException(status_code=400, detail="All participants must be group members")
    if payload.shares and not {s.user_id for s in payload.shares}.issubset(members):
        raise HTTPException(status_code=400, detail="All share users must be group members")

    try:
        owed = compute_shares(payload.amount, payload.split_type, participants, payload.shares)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    share_meta: dict[int, Decimal | None] = {}
    for s in payload.shares:
        share_meta[s.user_id] = s.shares if s.shares is not None else s.amount

    expense = Expense(
        group_id=group.id,
        paid_by_id=payload.paid_by_id,
        description=payload.description.strip(),
        amount=payload.amount,
        split_type=SplitType(payload.split_type),
        category=payload.category,
        notes=payload.notes,
    )
    db.add(expense)
    db.flush()
    _apply_shares(expense, owed, share_meta)
    db.commit()
    return _load_expense(db, expense.id)  # type: ignore[return-value]


@router.get("/expenses/{expense_id}", response_model=ExpenseOut)
def get_expense(
    expense_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Expense:
    expense = _load_expense(db, expense_id)
    if not expense:
        raise HTTPException(status_code=404, detail="Expense not found")
    require_group_member(expense.group_id, user, db)
    return expense


@router.patch("/expenses/{expense_id}", response_model=ExpenseOut)
def update_expense(
    expense_id: int,
    payload: ExpenseUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Expense:
    expense = _load_expense(db, expense_id)
    if not expense:
        raise HTTPException(status_code=404, detail="Expense not found")
    require_group_member(expense.group_id, user, db)

    members = _member_ids(db, expense.group_id)
    if payload.paid_by_id is not None:
        if payload.paid_by_id not in members:
            raise HTTPException(status_code=400, detail="Payer must be a group member")
        expense.paid_by_id = payload.paid_by_id
    if payload.description is not None:
        expense.description = payload.description.strip()
    if payload.amount is not None:
        expense.amount = payload.amount
    if payload.split_type is not None:
        expense.split_type = SplitType(payload.split_type)
    if payload.category is not None:
        expense.category = payload.category
    if payload.notes is not None:
        expense.notes = payload.notes

    rebuild = any(
        v is not None
        for v in (payload.amount, payload.split_type, payload.participant_ids, payload.shares)
    )
    if rebuild:
        participants = (
            payload.participant_ids
            or ([s.user_id for s in payload.shares] if payload.shares else None)
            or [s.user_id for s in expense.shares]
        )
        shares_input = payload.shares or []
        try:
            owed = compute_shares(
                expense.amount,
                expense.split_type.value,
                participants,
                shares_input,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        share_meta = {
            s.user_id: (s.shares if s.shares is not None else s.amount) for s in shares_input
        }
        # Clear existing shares via delete for clean rebuild
        for existing in list(expense.shares):
            db.delete(existing)
        db.flush()
        for uid, amount in owed.items():
            db.add(
                ExpenseShare(
                    expense_id=expense.id,
                    user_id=uid,
                    owed_amount=amount,
                    share_value=share_meta.get(uid),
                )
            )

    db.commit()
    return _load_expense(db, expense.id)  # type: ignore[return-value]


@router.delete("/expenses/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_expense(
    expense_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    expense = db.get(Expense, expense_id)
    if not expense:
        raise HTTPException(status_code=404, detail="Expense not found")
    require_group_member(expense.group_id, user, db)
    db.delete(expense)
    db.commit()
