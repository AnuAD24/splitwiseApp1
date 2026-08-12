from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, require_group_member
from app.core.database import get_db
from app.models import Expense, ExpenseShare, Group, GroupMember, Settlement, User
from app.schemas import (
    BalanceEdge,
    DashboardOut,
    ExpenseOut,
    GroupBalances,
    GroupSummary,
    SettlementCreate,
    SettlementOut,
    UserBalance,
)
from app.services.balances import ZERO, money, net_balances, simplify_debts

router = APIRouter(tags=["balances"])


def _compute_group_nets(db: Session, group_id: int) -> dict[int, Decimal]:
    expenses = (
        db.query(Expense)
        .options(joinedload(Expense.shares))
        .filter(Expense.group_id == group_id)
        .all()
    )
    paid: dict[int, Decimal] = {}
    owed: dict[int, Decimal] = {}
    for exp in expenses:
        paid[exp.paid_by_id] = money(paid.get(exp.paid_by_id, ZERO) + money(exp.amount))
        for share in exp.shares:
            owed[share.user_id] = money(owed.get(share.user_id, ZERO) + money(share.owed_amount))

    settlements = db.query(Settlement).filter(Settlement.group_id == group_id).all()
    s_from: dict[int, Decimal] = {}
    s_to: dict[int, Decimal] = {}
    for s in settlements:
        s_from[s.from_user_id] = money(s_from.get(s.from_user_id, ZERO) + money(s.amount))
        s_to[s.to_user_id] = money(s_to.get(s.to_user_id, ZERO) + money(s.amount))

    member_ids = {
        r[0] for r in db.query(GroupMember.user_id).filter(GroupMember.group_id == group_id).all()
    }
    nets = net_balances(paid, owed, s_from, s_to)
    for mid in member_ids:
        nets.setdefault(mid, ZERO)
    return nets


@router.get("/groups/{group_id}/balances", response_model=GroupBalances)
def group_balances(
    group: Group = Depends(require_group_member),
    db: Session = Depends(get_db),
) -> GroupBalances:
    nets = _compute_group_nets(db, group.id)
    users = {u.id: u for u in db.query(User).filter(User.id.in_(nets.keys())).all()}

    net_list = [
        UserBalance(user=users[uid], net=amt)  # type: ignore[arg-type]
        for uid, amt in sorted(nets.items(), key=lambda x: x[1], reverse=True)
        if uid in users
    ]
    edges = simplify_debts(nets)
    simplified = [
        BalanceEdge(from_user=users[a], to_user=users[b], amount=amt)  # type: ignore[arg-type]
        for a, b, amt in edges
        if a in users and b in users
    ]
    return GroupBalances(
        group_id=group.id,
        currency=group.currency,
        nets=net_list,
        simplified=simplified,
    )


@router.get("/groups/{group_id}/settlements", response_model=list[SettlementOut])
def list_settlements(
    group: Group = Depends(require_group_member),
    db: Session = Depends(get_db),
) -> list[Settlement]:
    return (
        db.query(Settlement)
        .options(joinedload(Settlement.from_user), joinedload(Settlement.to_user))
        .filter(Settlement.group_id == group.id)
        .order_by(Settlement.created_at.desc())
        .all()
    )


@router.post(
    "/groups/{group_id}/settlements",
    response_model=SettlementOut,
    status_code=status.HTTP_201_CREATED,
)
def create_settlement(
    payload: SettlementCreate,
    group: Group = Depends(require_group_member),
    db: Session = Depends(get_db),
) -> Settlement:
    if payload.from_user_id == payload.to_user_id:
        raise HTTPException(status_code=400, detail="Cannot settle with yourself")

    member_ids = {
        r[0] for r in db.query(GroupMember.user_id).filter(GroupMember.group_id == group.id).all()
    }
    if payload.from_user_id not in member_ids or payload.to_user_id not in member_ids:
        raise HTTPException(status_code=400, detail="Both users must be group members")

    settlement = Settlement(
        group_id=group.id,
        from_user_id=payload.from_user_id,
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


@router.get("/dashboard", response_model=DashboardOut)
def dashboard(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DashboardOut:
    memberships = (
        db.query(GroupMember)
        .options(joinedload(GroupMember.group).joinedload(Group.members))
        .filter(GroupMember.user_id == user.id)
        .all()
    )

    you_owe = ZERO
    you_are_owed = ZERO
    summaries: list[GroupSummary] = []

    for m in memberships:
        g = m.group
        nets = _compute_group_nets(db, g.id)
        bal = nets.get(user.id, ZERO)
        if bal < ZERO:
            you_owe += abs(bal)
        elif bal > ZERO:
            you_are_owed += bal
        summaries.append(
            GroupSummary(
                id=g.id,
                name=g.name,
                description=g.description,
                currency=g.currency,
                member_count=len(g.members),
                your_balance=bal,
                created_at=g.created_at,
            )
        )

    summaries.sort(key=lambda x: x.created_at, reverse=True)

    group_ids = [m.group_id for m in memberships]
    recent: list[Expense] = []
    if group_ids:
        recent = (
            db.query(Expense)
            .options(
                joinedload(Expense.payer),
                joinedload(Expense.shares).joinedload(ExpenseShare.user),
            )
            .filter(Expense.group_id.in_(group_ids))
            .order_by(Expense.created_at.desc())
            .limit(8)
            .all()
        )

    return DashboardOut(
        you_owe=money(you_owe),
        you_are_owed=money(you_are_owed),
        net_balance=money(you_are_owed - you_owe),
        groups=summaries,
        recent_expenses=[ExpenseOut.model_validate(e) for e in recent],
    )
