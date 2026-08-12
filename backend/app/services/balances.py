"""Balance simplification and expense split helpers."""

from __future__ import annotations

from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal
from typing import Iterable

from app.schemas import ShareInput

CENT = Decimal("0.01")
ZERO = Decimal("0.00")


def money(value: Decimal | float | int | str) -> Decimal:
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def compute_shares(
    amount: Decimal,
    split_type: str,
    participant_ids: list[int],
    shares: list[ShareInput],
) -> dict[int, Decimal]:
    """Return user_id -> owed_amount for an expense."""
    amount = money(amount)

    if split_type == "equal":
        ids = participant_ids or [s.user_id for s in shares]
        if not ids:
            raise ValueError("Equal split requires at least one participant")
        n = len(ids)
        base = (amount / n).quantize(CENT, rounding=ROUND_HALF_UP)
        result = {uid: base for uid in ids}
        # Fix rounding remainder on the first participant
        total = sum(result.values(), ZERO)
        diff = amount - total
        result[ids[0]] = money(result[ids[0]] + diff)
        return result

    if split_type == "exact":
        if not shares:
            raise ValueError("Exact split requires share amounts")
        result: dict[int, Decimal] = {}
        for s in shares:
            if s.amount is None:
                raise ValueError("Exact split requires amount for each share")
            result[s.user_id] = money(s.amount)
        total = sum(result.values(), ZERO)
        if total != amount:
            raise ValueError(f"Share amounts ({total}) must equal expense amount ({amount})")
        return result

    if split_type == "shares":
        if not shares:
            raise ValueError("Shares split requires share weights")
        weights: dict[int, Decimal] = {}
        for s in shares:
            w = s.shares if s.shares is not None else s.amount
            if w is None or w <= 0:
                raise ValueError("Each share weight must be positive")
            weights[s.user_id] = Decimal(w)
        weight_sum = sum(weights.values(), Decimal("0"))
        result = {}
        allocated = ZERO
        items = list(weights.items())
        for i, (uid, w) in enumerate(items):
            if i == len(items) - 1:
                result[uid] = money(amount - allocated)
            else:
                part = money(amount * w / weight_sum)
                result[uid] = part
                allocated += part
        return result

    raise ValueError(f"Unknown split type: {split_type}")


def net_balances(
    paid: dict[int, Decimal],
    owed: dict[int, Decimal],
    settlements_from: dict[int, Decimal],
    settlements_to: dict[int, Decimal],
) -> dict[int, Decimal]:
    """
    Positive net => others owe this user.
    Negative net => this user owes others.
    """
    user_ids = set(paid) | set(owed) | set(settlements_from) | set(settlements_to)
    nets: dict[int, Decimal] = {}
    for uid in user_ids:
        # Paid expenses increase what you're owed; your share decreases it.
        # Settlements you pay reduce debt (increase net); received reduce credit.
        net = (
            money(paid.get(uid, ZERO))
            - money(owed.get(uid, ZERO))
            + money(settlements_from.get(uid, ZERO))
            - money(settlements_to.get(uid, ZERO))
        )
        nets[uid] = money(net)
    return nets


def simplify_debts(nets: dict[int, Decimal]) -> list[tuple[int, int, Decimal]]:
    """
    Greedy debt simplification.
    Returns list of (from_user_id, to_user_id, amount) meaning from owes to.
    """
    debtors: list[tuple[int, Decimal]] = []
    creditors: list[tuple[int, Decimal]] = []

    for uid, net in nets.items():
        if net < ZERO:
            debtors.append((uid, abs(net)))
        elif net > ZERO:
            creditors.append((uid, net))

    debtors.sort(key=lambda x: x[1], reverse=True)
    creditors.sort(key=lambda x: x[1], reverse=True)

    edges: list[tuple[int, int, Decimal]] = []
    i = j = 0
    while i < len(debtors) and j < len(creditors):
        d_id, d_amt = debtors[i]
        c_id, c_amt = creditors[j]
        pay = money(min(d_amt, c_amt))
        if pay > ZERO:
            edges.append((d_id, c_id, pay))
        d_amt -= pay
        c_amt -= pay
        if d_amt <= ZERO:
            i += 1
        else:
            debtors[i] = (d_id, d_amt)
        if c_amt <= ZERO:
            j += 1
        else:
            creditors[j] = (c_id, c_amt)

    return edges


def accumulate(pairs: Iterable[tuple[int, Decimal]]) -> dict[int, Decimal]:
    totals: dict[int, Decimal] = defaultdict(lambda: ZERO)
    for uid, amt in pairs:
        totals[uid] = money(totals[uid] + money(amt))
    return dict(totals)
