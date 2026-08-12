from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, require_group_member
from app.core.database import get_db
from app.models import Expense, ExpenseShare, Group, GroupMember, Settlement, User
from app.schemas import (
    GroupCreate,
    GroupOut,
    GroupSummary,
    GroupUpdate,
    MemberAdd,
    MemberOut,
)
from app.services.balances import ZERO, money, net_balances, simplify_debts

router = APIRouter(prefix="/groups", tags=["groups"])


def _load_group(db: Session, group_id: int) -> Group | None:
    return (
        db.query(Group)
        .options(joinedload(Group.members).joinedload(GroupMember.user))
        .filter(Group.id == group_id)
        .first()
    )


def _user_group_balance(db: Session, group: Group, user_id: int) -> Decimal:
    expenses = (
        db.query(Expense)
        .options(joinedload(Expense.shares))
        .filter(Expense.group_id == group.id)
        .all()
    )
    paid: dict[int, Decimal] = {}
    owed: dict[int, Decimal] = {}
    for exp in expenses:
        paid[exp.paid_by_id] = money(paid.get(exp.paid_by_id, ZERO) + money(exp.amount))
        for share in exp.shares:
            owed[share.user_id] = money(owed.get(share.user_id, ZERO) + money(share.owed_amount))

    settlements = db.query(Settlement).filter(Settlement.group_id == group.id).all()
    s_from: dict[int, Decimal] = {}
    s_to: dict[int, Decimal] = {}
    for s in settlements:
        s_from[s.from_user_id] = money(s_from.get(s.from_user_id, ZERO) + money(s.amount))
        s_to[s.to_user_id] = money(s_to.get(s.to_user_id, ZERO) + money(s.amount))

    nets = net_balances(paid, owed, s_from, s_to)
    return nets.get(user_id, ZERO)


@router.get("", response_model=list[GroupSummary])
def list_groups(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[GroupSummary]:
    memberships = (
        db.query(GroupMember)
        .options(joinedload(GroupMember.group).joinedload(Group.members))
        .filter(GroupMember.user_id == user.id)
        .all()
    )
    result: list[GroupSummary] = []
    for m in memberships:
        g = m.group
        result.append(
            GroupSummary(
                id=g.id,
                name=g.name,
                description=g.description,
                currency=g.currency,
                member_count=len(g.members),
                your_balance=_user_group_balance(db, g, user.id),
                created_at=g.created_at,
            )
        )
    result.sort(key=lambda x: x.created_at, reverse=True)
    return result


@router.post("", response_model=GroupOut, status_code=status.HTTP_201_CREATED)
def create_group(
    payload: GroupCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Group:
    group = Group(
        name=payload.name.strip(),
        description=payload.description,
        currency=payload.currency.upper(),
        created_by_id=user.id,
    )
    db.add(group)
    db.flush()

    db.add(GroupMember(group_id=group.id, user_id=user.id, is_admin=True))

    for email in payload.member_emails:
        member = db.query(User).filter(User.email == email.lower()).first()
        if not member:
            raise HTTPException(status_code=400, detail=f"No user with email {email}")
        if member.id == user.id:
            continue
        db.add(GroupMember(group_id=group.id, user_id=member.id, is_admin=False))

    db.commit()
    return _load_group(db, group.id)  # type: ignore[return-value]


@router.get("/{group_id}", response_model=GroupOut)
def get_group(
    group: Group = Depends(require_group_member),
    db: Session = Depends(get_db),
) -> Group:
    return _load_group(db, group.id)  # type: ignore[return-value]


@router.patch("/{group_id}", response_model=GroupOut)
def update_group(
    payload: GroupUpdate,
    group: Group = Depends(require_group_member),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Group:
    membership = (
        db.query(GroupMember)
        .filter(GroupMember.group_id == group.id, GroupMember.user_id == user.id)
        .first()
    )
    if not membership or not membership.is_admin:
        raise HTTPException(status_code=403, detail="Only admins can update the group")

    if payload.name is not None:
        group.name = payload.name.strip()
    if payload.description is not None:
        group.description = payload.description
    if payload.currency is not None:
        group.currency = payload.currency.upper()
    db.commit()
    return _load_group(db, group.id)  # type: ignore[return-value]


@router.post("/{group_id}/members", response_model=MemberOut, status_code=status.HTTP_201_CREATED)
def add_member(
    payload: MemberAdd,
    group: Group = Depends(require_group_member),
    db: Session = Depends(get_db),
) -> GroupMember:
    member_user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not member_user:
        raise HTTPException(status_code=404, detail="User not found. They must register first.")

    existing = (
        db.query(GroupMember)
        .filter(GroupMember.group_id == group.id, GroupMember.user_id == member_user.id)
        .first()
    )
    if existing:
        raise HTTPException(status_code=400, detail="User is already a member")

    membership = GroupMember(group_id=group.id, user_id=member_user.id, is_admin=False)
    db.add(membership)
    db.commit()
    db.refresh(membership)
    membership = (
        db.query(GroupMember)
        .options(joinedload(GroupMember.user))
        .filter(GroupMember.id == membership.id)
        .first()
    )
    return membership  # type: ignore[return-value]


@router.delete("/{group_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_member(
    user_id: int,
    group: Group = Depends(require_group_member),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    actor = (
        db.query(GroupMember)
        .filter(GroupMember.group_id == group.id, GroupMember.user_id == user.id)
        .first()
    )
    if user_id != user.id and (not actor or not actor.is_admin):
        raise HTTPException(status_code=403, detail="Only admins can remove other members")

    target = (
        db.query(GroupMember)
        .filter(GroupMember.group_id == group.id, GroupMember.user_id == user_id)
        .first()
    )
    if not target:
        raise HTTPException(status_code=404, detail="Member not found")

    admin_count = (
        db.query(GroupMember)
        .filter(GroupMember.group_id == group.id, GroupMember.is_admin.is_(True))
        .count()
    )
    if target.is_admin and admin_count <= 1:
        raise HTTPException(status_code=400, detail="Cannot remove the last admin")

    db.delete(target)
    db.commit()
