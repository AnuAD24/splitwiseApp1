"""Itemized bill share calculation."""

from __future__ import annotations

from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal

from app.models import ItemSplit

CENT = Decimal("0.01")
ZERO = Decimal("0.00")


def money(value: Decimal | float | int | str) -> Decimal:
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def compute_participant_owes(
    participant_ids: list[int],
    items: list[dict],
    tax_amount: Decimal,
) -> dict[int, Decimal]:
    """
    items: [{amount, split: 'person'|'equal', assigned_user_id?}]
    - person items → full amount to assigned user
    - equal items → split equally across all participants
    - tax → split equally across all participants
    """
    if not participant_ids:
        raise ValueError("At least one participant is required")

    owes: dict[int, Decimal] = {uid: ZERO for uid in participant_ids}
    n = len(participant_ids)

    for item in items:
        amount = money(item["amount"])
        split = item["split"]
        if split == ItemSplit.person or split == "person":
            uid = item.get("assigned_user_id")
            if uid is None:
                raise ValueError("Person-assigned items need assigned_user_id")
            if uid not in owes:
                raise ValueError("Assigned user must be a participant")
            owes[uid] = money(owes[uid] + amount)
        elif split == ItemSplit.equal or split == "equal":
            base = (amount / n).quantize(CENT, rounding=ROUND_HALF_UP)
            allocated = ZERO
            for i, uid in enumerate(participant_ids):
                if i == n - 1:
                    part = money(amount - allocated)
                else:
                    part = base
                    allocated += part
                owes[uid] = money(owes[uid] + part)
        else:
            raise ValueError(f"Unknown item split: {split}")

    tax = money(tax_amount)
    if tax > ZERO:
        base = (tax / n).quantize(CENT, rounding=ROUND_HALF_UP)
        allocated = ZERO
        for i, uid in enumerate(participant_ids):
            if i == n - 1:
                part = money(tax - allocated)
            else:
                part = base
                allocated += part
            owes[uid] = money(owes[uid] + part)

    return owes


def pairwise_balance_delta(
    paid_by_id: int,
    owes: dict[int, Decimal],
) -> dict[tuple[int, int], Decimal]:
    """
    Returns directed edges (from, to) -> amount meaning from owes to.
    Only pairs involving the payer vs each other participant.
    """
    edges: dict[tuple[int, int], Decimal] = {}
    for uid, share in owes.items():
        if uid == paid_by_id or share <= ZERO:
            continue
        edges[(uid, paid_by_id)] = money(share)
    return edges


def net_friend_balances(
    expense_edges: list[tuple[int, int, Decimal]],
    settlements: list[tuple[int, int, Decimal]],
) -> dict[tuple[int, int], Decimal]:
    """
    Collapse all directed debts into net pairwise balances.
    Result key (a, b) with a < b: positive means a is owed by b (b owes a).
    Stored as signed: positive => first user is owed by second.
    Actually we return dict keyed by frozenset or ordered pair with sign from perspective.
    Simpler: return dict[(debtor, creditor)] = amount after netting.
    """
    raw: dict[tuple[int, int], Decimal] = defaultdict(lambda: ZERO)

    for debtor, creditor, amount in expense_edges:
        raw[(debtor, creditor)] = money(raw[(debtor, creditor)] + money(amount))

    # settlement: from pays to → reduces from→to debt (or creates reverse)
    for from_id, to_id, amount in settlements:
        raw[(from_id, to_id)] = money(raw[(from_id, to_id)] - money(amount))

    # Net opposing directions
    nets: dict[tuple[int, int], Decimal] = {}
    seen: set[tuple[int, int]] = set()
    for a, b in list(raw.keys()):
        if (a, b) in seen or (b, a) in seen:
            continue
        seen.add((a, b))
        seen.add((b, a))
        ab = money(raw.get((a, b), ZERO))
        ba = money(raw.get((b, a), ZERO))
        diff = money(ab - ba)
        if diff > ZERO:
            nets[(a, b)] = diff  # a owes b
        elif diff < ZERO:
            nets[(b, a)] = money(-diff)  # b owes a
    return nets
